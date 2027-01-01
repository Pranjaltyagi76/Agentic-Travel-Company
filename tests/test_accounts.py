"""Accounts: Google sign-in, private plans, daily limits and deleting it all."""

import base64
import hashlib
import json
import time
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

import pytest

import backend.accounts as accounts_module
from backend.accounts import (
    LOGIN_COOKIE, SESSION_COOKIE, AccountStore, GoogleConfig, safe_next)
from backend.limits import COSTS, LimitReached, Limits
from memory.company_memory import CompanyMemory

from tests.test_api import read_stream, start


def id_token(**claims):
    claims = {"iss": "https://accounts.google.com", "aud": "client-id",
              "exp": time.time() + 600, "sub": "google-42",
              "email": "meera@example.com", "email_verified": True,
              "name": "Meera", **claims}
    part = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{part({'alg': 'RS256'})}.{part(claims)}.signature"


class Google:
    """Stands in for Google's token endpoint."""

    def __init__(self, monkeypatch, **claims):
        self.posted = []
        self.claims = claims
        monkeypatch.setattr(accounts_module.requests, "post", self.post)

    def post(self, url, data, timeout):
        self.posted.append((url, data))

        class Reply:
            def raise_for_status(_):
                pass

            def json(_):
                return {"id_token": id_token(**self.claims)}
        return Reply()


def begin_login(browser, next_path="/plan/x"):
    response = browser.get(f"/api/auth/login?next={next_path}",
                           follow_redirects=False)
    assert response.status_code == 302
    return response, parse_qs(urlparse(response.headers["location"]).query)


def test_signing_in_with_google(site, monkeypatch):
    google = Google(monkeypatch)
    browser = site.browser()
    assert browser.get("/api/me").json() == {
        "signin_available": True, "trips_per_day": 50,
        "user": None, "limits": None, "admin": False}

    response, query = begin_login(browser)
    assert response.headers["location"].startswith(
        "https://accounts.google.com/o/oauth2/v2/auth?")
    assert query["client_id"] == ["client-id"]
    assert query["redirect_uri"] == ["http://localhost:3000/api/auth/callback"]
    assert query["scope"] == ["openid email profile"]
    cookie = response.headers["set-cookie"]
    assert LOGIN_COOKIE in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie

    back = browser.get(f"/api/auth/callback?state={query['state'][0]}&code=abc",
                       follow_redirects=False)
    assert back.status_code == 303 and back.headers["location"] == "/plan/x"
    assert "HttpOnly" in back.headers["set-cookie"]

    # PKCE: Google got the verifier matching the challenge we sent.
    url, data = google.posted[0]
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(data["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    assert challenge == query["code_challenge"][0] and data["code"] == "abc"

    me = browser.get("/api/me").json()
    assert me["user"] == {"name": "Meera", "email": "meera@example.com"}
    assert me["limits"]["trips_left"] == 50

    # A login link works once.
    again = browser.get(f"/api/auth/callback?state={query['state'][0]}&code=abc",
                        follow_redirects=False)
    assert again.headers["location"] == "/?signin=failed"

    assert browser.post("/api/auth/logout").status_code == 204
    assert browser.get("/api/me").json()["user"] is None


@pytest.mark.parametrize("claims", [
    {"aud": "someone-else"}, {"email_verified": False},
    {"iss": "https://evil.example"}, {"exp": time.time() - 1}])
def test_sign_in_needs_google_to_vouch(site, monkeypatch, claims):
    Google(monkeypatch, **claims)
    browser = site.browser()
    _, query = begin_login(browser)
    back = browser.get(f"/api/auth/callback?state={query['state'][0]}&code=x",
                       follow_redirects=False)
    assert back.headers["location"] == "/?signin=failed"
    assert browser.get("/api/me").json()["user"] is None


def test_sign_in_must_start_in_the_same_browser(site, monkeypatch):
    Google(monkeypatch)
    _, query = begin_login(site.browser())
    other = site.browser()
    back = other.get(f"/api/auth/callback?state={query['state'][0]}&code=x",
                     follow_redirects=False)
    assert back.headers["location"] == "/?signin=failed"

    browser = site.browser()
    _, query = begin_login(browser)
    cancelled = browser.get(
        f"/api/auth/callback?state={query['state'][0]}&error=access_denied",
        follow_redirects=False)
    assert cancelled.headers["location"] == "/?signin=cancelled"


def test_login_only_returns_to_this_site():
    for path in ("//evil.example/x", "https://evil.example", "\\\\evil", "", None):
        assert safe_next(path) == "/"
    assert safe_next("/plan/abc?x=1") == "/plan/abc?x=1"


def test_without_google_keys_sign_in_is_off(db):
    google = GoogleConfig("", "", "http://localhost:3000")
    assert not google.enabled
    assert GoogleConfig("a", "b", "https://travel.example").secure


def test_plans_are_private(site):
    asha, ravi, anonymous = site.browser("asha"), site.browser("ravi"), site.browser()
    run_id = start(asha)
    read_stream(asha, run_id)
    assert anonymous.post("/api/runs", json={"query": "Goa trip"}).status_code == 401
    assert anonymous.get(f"/api/runs/{run_id}").status_code == 401
    for path in ("", "/stream", "/pdf", "/map"):
        assert ravi.get(f"/api/runs/{run_id}{path}").status_code == 404
    assert ravi.post(f"/api/runs/{run_id}/decision",
                     json={"decision": "approve"}).status_code == 404
    assert ravi.post("/api/trips", json={"run_id": run_id}).status_code == 404


def test_changes_must_come_from_the_site(client):
    assert client.post("/api/runs", json={"query": "Goa trip"},
                       headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/runs", json={"query": "Goa trip"},
                       headers={"Origin": "http://localhost:3000"}).status_code == 201


def test_daily_trip_limit_over_the_api(site, client):
    site.limits.trips = 1
    start(client)
    over = client.post("/api/runs", json={"query": "Goa trip"})
    assert over.status_code == 429
    assert over.json()["limit"] == "trips"
    assert client.get("/api/me").json()["limits"]["trips_left"] == 0
    # Someone else still can.
    assert site.browser("ravi").post(
        "/api/runs", json={"query": "Goa trip"}).status_code == 201


def test_deleting_an_account_removes_everything(site, client):
    run_id = start(client)
    read_stream(client, run_id)
    client.post(f"/api/runs/{run_id}/decision", json={"decision": "approve"})
    trip_id = client.post("/api/trips", json={"run_id": run_id}).json()["trip_id"]

    assert client.delete("/api/me").status_code == 204
    assert client.get("/api/me").json()["user"] is None
    assert site.browser().get(f"/api/trips/{trip_id}").status_code == 404
    assert site.service.store.get(run_id) is None
    assert site.service.plan(run_id) == {}
    # Signing in again starts afresh.
    assert site.browser("asha").get("/api/trips").json() == []


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 26, 10, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


def test_limits_per_person_per_day(db):
    clock = Clock()
    limits = Limits(db, trips=2, changes=1, daily_calls=1000, now=clock)
    limits.spend("asha", "trip")
    limits.spend("asha", "trip")
    with pytest.raises(LimitReached) as reached:
        limits.spend("asha", "trip")
    assert reached.value.limit == "trips"
    assert reached.value.resets_at == "2026-12-27T00:00:00+00:00"
    limits.spend("asha", "change")
    with pytest.raises(LimitReached):
        limits.spend("asha", "change")
    limits.spend("ravi", "trip")

    limits.refund("asha", "trip")
    assert limits.status("asha")["trips_left"] == 1

    clock.now = datetime(2026, 12, 27, 0, 1, tzinfo=timezone.utc)
    assert limits.status("asha")["trips_left"] == 2


def test_limits_for_everyone_together(db):
    limits = Limits(db, trips=10, changes=10, daily_calls=COSTS["trip"] * 2 + 1)
    limits.spend("asha", "trip")
    limits.spend("ravi", "trip")
    assert limits.status("meera")["paused"]
    with pytest.raises(LimitReached) as reached:
        limits.spend("meera", "trip")
    assert reached.value.limit == "everyone"
    # A refused trip doesn't count against the person.
    assert limits.status("meera")["trips_left"] == 10
    with pytest.raises(LimitReached):
        limits.spend("meera", "retry")


def test_memory_is_kept_per_person(db):
    memory = CompanyMemory(db)
    memory.add("Goa", 40000, True, "loved it", "asha")
    memory.add("Bali", 90000, False, "too far", "ravi")
    memory.add("Goa", 30000, True, "no account", "")
    assert [t["comments"] for t in memory.load(user_id="asha")] == ["loved it"]
    assert [t["comments"] for t in memory.load("Goa", "")] == ["no account"]
    memory.forget("asha")
    assert memory.load(user_id="asha") == []
    assert len(memory.load(user_id="ravi")) == 1


def test_sessions_end_and_expire(db, monkeypatch):
    store = AccountStore(db)
    user = store.upsert_user("google-1", "a@example.com", "A")
    assert store.upsert_user("google-1", "new@example.com", "A") == user
    token = store.new_session(user)
    assert store.user_for(token).email == "new@example.com"
    assert store.user_for("guess") is None and store.user_for(None) is None
    store.end_session(token)
    assert store.user_for(token) is None

    old = store.new_session(user)
    monkeypatch.setattr(accounts_module.time, "time",
                        lambda: 4_000_000_000.0)
    assert store.user_for(old) is None


def test_daily_cleanup(site, client, monkeypatch):
    import backend.main as main

    run_id = start(client)
    read_stream(client, run_id)
    anyone = site.browser()
    assert anyone.get("/api/cron/cleanup").status_code == 401   # no secret set
    monkeypatch.setenv("CRON_SECRET", "s" * 32)
    assert anyone.get("/api/cron/cleanup").status_code == 401
    assert anyone.get("/api/cron/cleanup", headers={
        "Authorization": "Bearer wrong"}).status_code == 401

    ok = {"Authorization": "Bearer " + "s" * 32}
    assert anyone.get("/api/cron/cleanup", headers=ok).json()["plans"] == 0
    monkeypatch.setattr(main, "KEEP_RUNS_DAYS", -1)       # everything is old
    assert anyone.get("/api/cron/cleanup", headers=ok).json()["plans"] == 1
    assert site.service.store.get(run_id) is None
    assert client.get(f"/api/runs/{run_id}").status_code == 404


def test_vercel_defaults(monkeypatch):
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "trips.example.app")
    monkeypatch.delenv("PUBLIC_URL", raising=False)
    google = GoogleConfig.from_env()
    assert google.public_url == "https://trips.example.app"
    assert google.redirect_uri == "https://trips.example.app/api/auth/callback"
    assert google.secure
