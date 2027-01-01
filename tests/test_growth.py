"""The line of plans, the second AI provider, monitoring and the admin page."""

import json
import logging
import threading
import time
from types import SimpleNamespace

import pytest
import requests
from langchain_core.runnables import RunnableLambda

import backend.jobs as jobs_module
import config.cloudflare as cloudflare
import config.metrics as metrics
from backend.jobs import Jobs
from backend.limits import LimitReached, Limits
from backend.monitor import Monitor, safe_message
from backend.run_service import RunService
from backend.run_store import AWAITING_REVIEW, FAILED
from tests.test_run_service import FakeTravel


def until(check, seconds=20):
    end = time.time() + seconds
    while not check():
        assert time.time() < end, "took too long"
        time.sleep(0.01)


# ── Waiting in line ──────────────────────────────────────────────────────

@pytest.fixture
def travel():
    return FakeTravel()


@pytest.fixture
def line(db, travel):
    """A service that makes one plan at a time, held until `go` is set."""
    service = RunService(db, travel.graph, at_once=1)
    go = threading.Event()
    travel.hooks["planner_agent"] = lambda: go.wait(20)

    def ask(query):
        time.sleep(0.02)   # Clocks on Windows tick slowly.
        return service.store.create(query)

    yield SimpleNamespace(service=service, go=go, ask=ask, store=service.store)
    go.set()
    until(lambda: service.start_next() or not service.store.unfinished())


def test_plans_wait_their_turn_and_nobody_has_to_watch(line):
    first, second, third = (line.ask(q) for q in ("Goa", "Bali", "Rome"))
    for _ in range(3):
        line.service.start_next()
    assert [line.service.ahead_of(r) for r in (first, second, third)] == [
        None, 0, 1]
    assert line.store.get(second).attempts == 0
    line.go.set()
    # Each plan that finishes starts the next.
    until(lambda: not line.store.unfinished())
    assert {line.store.get(r).status for r in (first, second, third)} == {
        AWAITING_REVIEW}
    recent = line.store.recent(time.time() - 60)
    assert len(recent) == 3
    assert all(r["took"] is not None and r["waited"] >= 0 for r in recent)


def test_trying_again_goes_to_the_back_of_the_line(line, db):
    failed = line.ask("Goa")
    db.execute("UPDATE runs SET status = ?", (FAILED,))
    other = line.ask("Bali")
    time.sleep(0.02)
    assert line.store.retry(failed)
    assert [r.run_id for r in line.store.unfinished()] == [other, failed]


def test_a_plan_that_keeps_breaking_does_not_block_the_line(line, db):
    broken, fine = line.ask("Goa"), line.ask("Bali")
    db.execute("UPDATE runs SET attempts = 5 WHERE run_id = ?", (broken,))
    line.go.set()
    line.service.start_next()
    assert line.store.get(broken).status == FAILED
    line.service.start_next()
    until(lambda: line.store.get(fine).status == AWAITING_REVIEW)


def test_people_are_told_how_many_are_ahead(client, site, monkeypatch):
    monkeypatch.setattr("backend.main.MAX_STREAM_SECONDS", 0.3)
    site.service.at_once = 1
    ids = []
    for query in ("Goa trip", "Bali trip", "Rome trip"):
        ids.append(client.post("/api/runs", json={"query": query}).json()["run_id"])
        time.sleep(0.02)
    # Someone else's server is busy with the first.
    assert site.service.store.acquire(ids[0], "other", 30, 5)
    text = client.get(f"/api/runs/{ids[2]}/stream").text
    assert 'event: queue\ndata: {"ahead": 1}' in text
    assert text.count("event: queue") == 1
    assert site.jobs.woken == 3


# ── The job that keeps the line moving ───────────────────────────────────

@pytest.fixture
def jobs(line, db, monkeypatch):
    monkeypatch.setattr(jobs_module, "POLL_SECONDS", 0.01)
    return Jobs(line.service, db, "https://site.example")


def test_the_job_empties_the_line(jobs, line):
    ids = [line.ask(q) for q in ("Goa", "Bali")]
    line.go.set()
    jobs.work()
    assert {line.store.get(r).status for r in ids} == {AWAITING_REVIEW}


def test_only_one_job_moves_the_line(jobs, line, db):
    other = Jobs(line.service, db, "https://site.example")
    assert other._hold("someone")
    run = line.ask("Goa")
    jobs.work()
    assert line.store.get(run).attempts == 0
    db.execute("UPDATE queue_worker SET until = 0")
    line.go.set()
    jobs.work()
    assert line.store.get(run).status == AWAITING_REVIEW


def test_out_of_time_the_job_calls_itself_again(jobs, line, monkeypatch):
    monkeypatch.setattr(jobs_module, "WORK_SECONDS", 0.05)
    woken = []
    monkeypatch.setattr(jobs, "wake", lambda: woken.append(1))
    line.ask("Goa")
    jobs.work()
    assert woken == [1]


def test_on_vercel_the_site_calls_itself(jobs, line, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("CRON_SECRET", "s3cret")
    sent = []

    def post(url, **options):
        sent.append((url, options["headers"]["Authorization"]))
        raise requests.ReadTimeout

    monkeypatch.setattr(requests, "post", post)
    jobs.wake()
    assert sent == [("https://site.example/api/jobs/work", "Bearer s3cret")]

    def broken(*args, **options):
        raise requests.ConnectionError("s3cret")

    monkeypatch.setattr(requests, "post", broken)
    jobs.wake()   # Asking for a plan must still work.


def test_elsewhere_plans_just_start(jobs, line):
    run = line.ask("Goa")
    jobs.wake()
    until(lambda: line.store.get(run).attempts == 1)


def test_strangers_cant_start_the_job(client, monkeypatch):
    monkeypatch.setenv("CRON_SECRET", "s3cret")
    assert client.post("/api/jobs/work").status_code == 401


# ── The second AI provider ───────────────────────────────────────────────

@pytest.fixture
def cloud(monkeypatch):
    """Cloudflare, set up, answering with whatever is in `replies`."""
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account-1")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token-1")
    monkeypatch.setattr(cloudflare.time, "sleep", lambda seconds: None)
    replies, sent = [], []

    def post(url, **options):
        sent.append((url, options))
        status, body = replies.pop(0)
        if isinstance(status, Exception):
            raise status
        reply = requests.Response()
        reply.status_code = status
        reply._content = json.dumps(body).encode()
        return reply

    monkeypatch.setattr(requests, "post", post)
    return SimpleNamespace(replies=replies, sent=sent)


GOOD = (200, {"choices": [{"message": {"content": '{"ok": true}'}}],
              "usage": {"prompt_tokens": 10, "completion_tokens": 5}})


def test_without_settings_there_is_no_second_provider(db):
    assert cloudflare.make("openai/gpt-oss-120b") is None
    assert Limits(db).daily_calls == 170


def test_cloudflare_takes_over_when_groq_cannot(cloud, db):
    calls = []
    metrics.call_listeners.append(lambda *call: calls.append(call))
    try:
        cloud.replies.append(GOOD)
        backup = cloudflare.make(
            "openai/gpt-oss-120b", callbacks=[metrics.ModelMeter("cloudflare/x")])

        def busy(_):
            raise RuntimeError("429")

        reply = RunnableLambda(busy).with_fallbacks([backup]).invoke("Plan it")
    finally:
        metrics.call_listeners.pop()
    assert reply.content == '{"ok": true}'
    assert calls == [("cloudflare/x", True, 15)]
    url, options = cloud.sent[0]
    assert "account-1" in url
    assert options["headers"]["Authorization"] == "Bearer token-1"
    assert options["json"]["model"] == "@cf/openai/gpt-oss-120b"
    assert options["json"]["messages"] == [{"role": "user", "content": "Plan it"}]
    assert options["json"]["max_tokens"] > 4000
    assert Limits(db).daily_calls == 270


@pytest.mark.parametrize("bad,tries,status", [
    ((429, {"errors": [{"code": 3036, "message": "used up"}]}), 1, 429),
    ((429, {"errors": [{"code": 3040}]}), 2, 429),
    ((503, {}), 2, 503),
    ((401, {"errors": [{"code": 10000}]}), 1, 401),
    ((200, {"result": None}), 1, 200),
    ((requests.ConnectionError("to account-1 with token-1"), None), 1, 0),
])
def test_cloudflare_problems_are_safe_to_log(cloud, bad, tries, status):
    cloud.replies.extend([bad, bad])
    with pytest.raises(cloudflare.CloudflareError) as problem:
        cloudflare.make("openai/gpt-oss-20b").invoke("x")
    assert len(cloud.sent) == tries
    assert problem.value.status_code == status
    assert "account-1" not in str(problem.value)
    assert problem.value.__cause__ is None


def test_cloudflare_is_asked_twice_when_it_is_only_busy(cloud):
    cloud.replies.extend([(429, {"errors": [{"code": 3040}]}), GOOD])
    assert cloudflare.make("openai/gpt-oss-20b").invoke("x").content


# ── Monitoring ───────────────────────────────────────────────────────────

def record(message, *args, exc_info=None):
    return logging.LogRecord(
        "travel.test", logging.WARNING, "", 1, message, args, exc_info)


def test_problems_are_kept_without_what_was_filled_in():
    assert safe_message(record("Run %s failed: %s", "abc", ValueError("key"))) == (
        "Run … failed: ValueError")
    assert safe_message(record("%r at 50%% of %.2f", "Asha", 1.5)) == (
        "… at 50%% of …")
    error = (KeyError, KeyError("secret"), None)
    assert safe_message(record("It broke", exc_info=error)) == (
        "It broke (KeyError)")


def test_problems_are_counted(db):
    monitor = Monitor(db)
    log = logging.getLogger("travel.growth_test")
    log.addHandler(monitor)
    try:
        for name in ("a", "b"):
            log.warning("Lookup of %s failed", name)
        log.error("Broken")
        log.info("Fine")
    finally:
        log.removeHandler(monitor)
    found = {(p["message"], p["level"], p["times"]) for p in monitor.problems()}
    assert found == {("Lookup of … failed", "warning", 2), ("Broken", "error", 1)}
    monitor.ai_call("groq/x", True, 100)
    monitor.ai_call("groq/x", False, 0)
    assert monitor.models_today() == [
        {"model": "groq/x", "calls": 2, "failed": 1, "tokens": 100}]
    db.execute("UPDATE problems SET day = '2020-01-01'")
    assert monitor.prune() == 2


def test_counting_never_gets_in_the_way(db):
    monitor = Monitor(db)
    db.execute("DROP TABLE problems")
    monitor.emit(record("x"))


def test_a_broken_page_is_noticed_without_its_address(site, monkeypatch):
    seen = []
    log = logging.getLogger("travel.main")
    handler = logging.Handler()
    handler.emit = lambda r: seen.append(safe_message(r))
    log.addHandler(handler)
    monkeypatch.setattr(site.trips, "get_trip", lambda trip_id: 1 / 0)
    try:
        with pytest.raises(ZeroDivisionError):
            site.browser("asha").get(f"/api/trips/{'a' * 32}")
    finally:
        log.removeHandler(handler)
    assert seen == ["GET /api/trips/{trip_id} failed (ZeroDivisionError)"]


# ── The admin page ───────────────────────────────────────────────────────

@pytest.fixture
def boss(site, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAILS", "other@example.com, BOSS@example.com")
    return site.browser("boss")


def test_only_admins_can_look(site, boss):
    assert boss.get("/api/me").json()["admin"] is True
    for browser, status in ((site.browser(), 401), (site.browser("eve"), 404)):
        assert browser.get("/api/admin").status_code == status
        assert browser.put("/api/admin/planning",
                           json={"stopped": True}).status_code == status
        assert browser.get("/api/me").json()["admin"] is False


def test_nobody_is_admin_unless_named(site):
    assert site.browser("eve").get("/api/admin").status_code == 404


def test_what_admins_see(site, boss):
    asha = site.browser("asha")
    run = asha.post("/api/runs", json={"query": "Honeymoon in Goa"}).json()["run_id"]
    asha.get(f"/api/runs/{run}/stream")
    asha.post("/api/trips", json={"run_id": run})
    reply = boss.get("/api/admin")
    now = reply.json()
    assert len(now["days"]) == 14
    assert {k: now["days"][0][k] for k in ("people", "trips", "ai_calls")} == {
        "people": 1, "trips": 1, "ai_calls": 8}
    assert now["queue"] == {"working": 0, "waiting": 0, "at_once": 2}
    assert now["plans"]["asked"] == 1 and now["plans"]["failed"] == 0
    assert now["plans"]["latest"][0]["status"] == "awaiting_review"
    assert (now["people"], now["trips"], now["backup"]) == (2, 1, False)
    assert now["storage"]["database"] > 0
    for private in ("Asha", "asha@", "Goa", "Honeymoon", run):
        assert private not in reply.text


def test_admins_can_stop_planning(site, boss):
    asha = site.browser("asha")
    run = asha.post("/api/runs", json={"query": "Goa trip"}).json()["run_id"]
    asha.get(f"/api/runs/{run}/stream")
    assert boss.put("/api/admin/planning", json={"stopped": True}).json() == {
        "stopped": True}
    limits = asha.get("/api/me").json()["limits"]
    assert limits["stopped"] and limits["paused"]
    left = limits["trips_left"]
    for path, body in (("", {"query": "Bali trip"}),
                       (f"/{run}/decision", {"decision": "revise", "comments": "c"}),
                       (f"/{run}/retry", {})):
        refused = asha.post(f"/api/runs{path}", json=body)
        assert (refused.status_code, refused.json()["limit"]) == (429, "stopped")
    # Approving needs no AI.
    assert asha.post(f"/api/runs/{run}/decision",
                     json={"decision": "approve"}).json()["status"] == "approved"
    boss.put("/api/admin/planning", json={"stopped": False})
    assert asha.get("/api/me").json()["limits"]["trips_left"] == left
    assert asha.post("/api/runs", json={"query": "Bali trip"}).status_code == 201


def test_stopping_is_a_limit_of_its_own(db):
    limits = Limits(db)
    limits.set_stopped(True)
    with pytest.raises(LimitReached) as stop:
        limits.spend("a", "trip")
    assert stop.value.limit == "stopped"
    assert limits.days(2)[0]["trips"] == 0
