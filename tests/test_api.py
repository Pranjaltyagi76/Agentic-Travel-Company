"""The HTTP API, end to end on the real graph with stubbed network calls."""

import json
from datetime import date, timedelta
import uuid

import pytest
from fastapi.testclient import TestClient

import backend.main as main
from graph.workflow import RESEARCH_AGENTS

def read_stream(client, run_id, after=None):
    """Follow a run to its end; returns (events, end)."""
    headers = {"Last-Event-ID": str(after)} if after else {}
    response = client.get(f"/api/runs/{run_id}/stream", headers=headers)
    assert response.headers["content-type"].startswith("text/event-stream")
    events = []
    for block in response.text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.split("\n"))
        if fields["event"] == "end":
            return events, json.loads(fields["data"])
        events.append({"id": int(fields["id"]), **json.loads(fields["data"])})
    raise AssertionError("stream stopped without an end event")


def start(client, query="3 days in Goa"):
    response = client.post("/api/runs", json={"query": query})
    assert response.status_code == 201
    return response.json()["run_id"]


def test_plan_revise_approve_save(client, site):
    run_id = start(client)
    events, end = read_stream(client, run_id)
    assert end == {"status": "awaiting_review", "error": ""}

    done = [e["agent"] for e in events if e["status"] == "completed"]
    assert done[:2] == ["memory_agent", "planner_agent"]
    assert set(done[2:9]) == set(RESEARCH_AGENTS)
    assert done[9:] == ["supervisor_agent", "critic_agent"]
    started = [e["agent"] for e in events if e["status"] == "started"]
    assert sorted(started) == sorted(done)

    # Results arrive with the agent that found them.
    hotel = next(e for e in events
                 if e["agent"] == "hotel_agent" and e["status"] == "completed")
    assert hotel["data"]["hotel_options"][0]["hotel_name"] == "H"

    # Reconnecting replays only what was missed.
    seen = events[4]["id"]
    assert read_stream(client, run_id, after=seen)[0] == events[5:]
    assert read_stream(client, run_id, after=events[-1]["id"])[0] == []
    replay = client.get(f"/api/runs/{run_id}/stream?after={seen}")
    assert replay.text.startswith(f"id: {seen + 1}\n")

    run = client.get(f"/api/runs/{run_id}").json()
    assert run["plan"]["extracted_requirements"]["destination"] == "Goa"
    assert run["revisions_left"] == 5

    url = f"/api/runs/{run_id}/decision"
    assert client.post(url, json={
        "decision": "revise", "comments": "make it 2 days"}).json() == {
            "run_id": run_id, "status": "running"}
    revised, end = read_stream(client, run_id, after=events[-1]["id"])
    assert end["status"] == "awaiting_review"
    # The agents re-run inside the revision are reported too.
    assert {"revision_agent", "hotel_agent", "critic_agent"} <= {
        e["agent"] for e in revised if e["status"] == "completed"}
    assert client.get(f"/api/runs/{run_id}").json()["revisions_left"] == 4

    assert client.post(url, json={"decision": "approve"}).json()[
        "status"] == "approved"
    assert client.post(url, json={"decision": "approve"}).status_code == 409

    assert client.get(f"/api/runs/{run_id}/pdf").content.startswith(b"%PDF")

    trip_id = client.post(
        "/api/trips", json={"run_id": run_id}).json()["trip_id"]
    # Saving the same plan again keeps one copy.
    assert client.post(
        "/api/trips", json={"run_id": run_id}).json()["trip_id"] == trip_id
    assert client.get(f"/api/runs/{run_id}").json()["saved_trip_id"] == trip_id
    assert [t["trip_id"] for t in client.get("/api/trips").json()] == [trip_id]
    assert client.get(f"/api/trips/{trip_id}").json()["plan"][
        "hotel_options"][0]["hotel_name"] == "H"
    assert client.get(f"/api/trips/{trip_id}/pdf").content.startswith(b"%PDF")

    # Holding the link lets someone view the trip, not delete it.
    stranger, anonymous = site.browser("ravi"), site.browser()
    assert anonymous.get(f"/api/trips/{trip_id}").status_code == 200
    assert anonymous.get(f"/api/trips/{trip_id}/pdf").status_code == 200
    assert stranger.get("/api/trips").json() == []
    assert stranger.delete(f"/api/trips/{trip_id}").status_code == 404
    assert client.delete(f"/api/trips/{trip_id}").status_code == 204
    assert client.get(f"/api/trips/{trip_id}").status_code == 404


def test_shared_trip_keeps_change_requests_private(client, site, db):
    run_id = start(client)
    read_stream(client, run_id)
    trip_id = client.post(
        "/api/trips", json={"run_id": run_id}).json()["trip_id"]
    # As saved by plans that were changed, including before this was fixed.
    plan = {"itinerary": [{"day": 1}], "revision_count": 1,
            "revision_history": [{"comments": "SECRET", "request": {}}]}
    db.execute("UPDATE saved_trips SET plan_json = ?",
               (json.dumps(plan),))

    response = site.browser().get(f"/api/trips/{trip_id}")
    assert "SECRET" not in response.text
    assert response.json()["plan"] == {
        "itinerary": [{"day": 1}], "revision_count": 1}


def test_unfinished_plan_cannot_be_used(client):
    run_id = start(client)
    assert client.post(f"/api/runs/{run_id}/decision",
                       json={"decision": "approve"}).status_code == 409
    assert client.get(f"/api/runs/{run_id}/pdf").status_code == 409
    assert client.post(f"/api/runs/{run_id}/retry").status_code == 409
    assert client.post("/api/trips", json={"run_id": run_id}
                       ).status_code == 409


def test_revisions_run_out(client, monkeypatch):
    monkeypatch.setattr(main, "MAX_REVISIONS", 0)
    run_id = start(client)
    read_stream(client, run_id)
    url = f"/api/runs/{run_id}/decision"
    assert client.post(url, json={
        "decision": "revise", "comments": "cheaper"}).status_code == 409
    assert client.post(url, json={"decision": "approve"}).status_code == 200


def test_long_streams_end_so_the_browser_reconnects(client, monkeypatch):
    monkeypatch.setattr(main, "MAX_STREAM_SECONDS", 0)
    response = client.get(f"/api/runs/{start(client)}/stream")
    assert "event: end" not in response.text


def test_bad_input(client, site):
    unknown = uuid.uuid4().hex
    for path in ("", "/stream", "/pdf"):
        assert client.get(f"/api/runs/{unknown}{path}").status_code == 404
        assert client.get(f"/api/runs/not-an-id{path}").status_code == 422
    for query in ("", "  a ", "x" * 1001):
        assert client.post(
            "/api/runs", json={"query": query}).status_code == 422
    assert client.post("/api/runs", content='{"query": "Goa \\ud800 trip"}',
                       headers={"Content-Type": "application/json"}
                       ).status_code == 422
    assert start(client, "Goa\0 trip")
    assert site.browser().get("/api/trips").status_code == 401  # signed out

    run_id = start(client)
    read_stream(client, run_id)
    assert client.post(f"/api/runs/{run_id}/decision", json={
        "decision": "revise", "comments": " "}).status_code == 422


def test_health(client, db, monkeypatch):
    assert client.get("/api/health").json() == {"status": "ok"}

    def down(*args):
        raise RuntimeError("password=secret")

    monkeypatch.setattr(db, "query", down)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert "secret" not in response.text


def test_trip_details_reach_the_plan(client):
    leave = date.today() + timedelta(40)
    response = client.post("/api/runs", json={
        "query": "Goa", "details": {
            "depart_date": leave.isoformat(),
            "return_date": (leave + timedelta(2)).isoformat(),
            "travelers": 2}})
    run_id = response.json()["run_id"]
    read_stream(client, run_id)
    found = client.get(f"/api/runs/{run_id}").json()["plan"][
        "extracted_requirements"]
    assert (found["depart_date"], found["days"], found["travelers"]) == (
        leave.isoformat(), 3, 2)

    refused = client.post("/api/runs", json={
        "query": "Goa", "details": {"return_date": leave.isoformat()}})
    assert refused.status_code == 422


def test_bookings_are_private_to_the_owner(client, site, db):
    run_id = start(client)
    read_stream(client, run_id)
    assert client.get(f"/api/runs/{run_id}").json()["bookings"] == {}
    trip_id = client.post(
        "/api/trips", json={"run_id": run_id}).json()["trip_id"]
    url = f"/api/trips/{trip_id}/bookings"

    first = {"name": "IndiGo", "paid": 31000}
    assert client.put(f"{url}/flight", json=first).json() == {"flight": first}
    flight = {"name": "Air India", "paid": 30500}
    client.put(f"{url}/flight", json=flight)
    hotel = {"name": "Palm House", "paid": 8000}
    both = {"flight": flight, "hotel": hotel}
    assert client.put(f"{url}/hotel", json=hotel).json() == both
    assert client.get(f"/api/runs/{run_id}").json()["bookings"] == both
    mine = client.get(f"/api/trips/{trip_id}").json()
    assert mine["mine"] is True and mine["bookings"] == both

    stranger = site.browser("ravi")
    for other, status in ((site.browser(), 401), (stranger, 404)):
        shared = other.get(f"/api/trips/{trip_id}")
        assert shared.json()["mine"] is False
        assert "30500" not in shared.text and "Air India" not in shared.text
        assert other.put(f"{url}/flight", json=first).status_code == status
        assert other.delete(f"{url}/flight").status_code == status

    for bad in ({"name": "", "paid": 1}, {"name": "X", "paid": 0},
                {"name": "X", "paid": -5}, {"name": "X"}):
        assert client.put(f"{url}/flight", json=bad).status_code == 422
    assert client.put(f"{url}/train", json=first).status_code == 422

    assert client.delete(f"{url}/flight").json() == {"hotel": hotel}
    client.delete(f"/api/trips/{trip_id}")
    assert db.query("SELECT COUNT(*) FROM trip_bookings") == [(0,)]


def test_deleting_an_account_deletes_its_bookings(client, db):
    run_id = start(client)
    read_stream(client, run_id)
    trip_id = client.post(
        "/api/trips", json={"run_id": run_id}).json()["trip_id"]
    client.put(f"/api/trips/{trip_id}/bookings/hotel",
               json={"name": "H", "paid": 1})
    assert client.delete("/api/me").status_code == 204
    assert db.query("SELECT COUNT(*) FROM trip_bookings") == [(0,)]
