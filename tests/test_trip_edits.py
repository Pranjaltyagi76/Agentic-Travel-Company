"""Changing a saved trip by hand: free, kept, and only for its owner."""

import re
from datetime import date, timedelta

import pytest

from backend.calendar_export import build_calendar
from backend.trip_edits import CantEdit, Choice, choose
from memory.trip_store import TripStore
from tests.test_api import read_stream, start

DAY = {"breakfast": "", "morning_activity": "Fort walk", "lunch": "Thali",
       "afternoon_activity": "", "dinner": "", "places": ["Fort Aguada"]}


@pytest.fixture
def trip(client):
    """An approved and saved trip; returns (run id, trip id)."""
    run_id = start(client)
    read_stream(client, run_id)
    client.post(f"/api/runs/{run_id}/decision", json={"decision": "approve"})
    return run_id, client.post(
        "/api/trips", json={"run_id": run_id}).json()["trip_id"]


def test_a_changed_day_shows_everywhere(client, site, trip, stub_agents):
    run_id, trip_id = trip
    calls = [llm.calls for llm in stub_agents]
    limits = client.get("/api/me").json()["limits"]
    url = f"/api/trips/{trip_id}/days/1"
    plan = client.put(url, json={**DAY, "lunch": "  Veg \n thali "}).json()["plan"]
    changed = {**DAY, "day": 1, "lunch": "Veg thali"}
    assert plan["itinerary"] == [changed] and plan["edited"] is True

    for page in (f"/api/runs/{run_id}", f"/api/trips/{trip_id}"):
        assert client.get(page).json()["plan"]["itinerary"] == [changed]
    shared = site.browser().get(f"/api/trips/{trip_id}").json()
    assert shared["plan"]["itinerary"] == [changed]
    # Saving the plan again keeps the changes.
    assert client.post(
        "/api/trips", json={"run_id": run_id}).json()["trip_id"] == trip_id
    assert client.get(f"/api/trips/{trip_id}").json()["plan"]["edited"]

    # Free: no AI and nothing off today's limits.
    assert [llm.calls for llm in stub_agents] == calls
    assert client.get("/api/me").json()["limits"] == limits


def test_days_that_make_no_sense_are_refused(client, trip):
    url = f"/api/trips/{trip[1]}/days"
    for number in (0, 2, -1, 99):
        assert client.put(f"{url}/{number}", json=DAY).status_code == 422
    for bad in ({}, {"lunch": "   "}, {"places": ["Fort Aguada"]},
                {**DAY, "lunch": "x" * 301}, {**DAY, "places": ["P"] * 9},
                {**DAY, "places": [""]}):
        assert client.put(f"{url}/1", json=bad).status_code == 422
    assert "edited" not in client.get(f"/api/trips/{trip[1]}").json()["plan"]


def test_only_the_owner_can_change_a_trip(client, site, trip):
    url = f"/api/trips/{trip[1]}"
    packing = {"items": [{"name": "Secret snacks", "packed": True}]}
    assert client.put(f"{url}/packing", json=packing).json() == {
        "packing": packing["items"]}
    assert client.get(url).json()["packing"] == packing["items"]
    assert client.get(
        f"/api/runs/{trip[0]}").json()["packing"] == packing["items"]
    for other, status in ((site.browser(), 401), (site.browser("ravi"), 404)):
        for path, body in (("days/1", DAY), ("packing", packing),
                           ("choice", {"kind": "hotel", "option": 0})):
            assert other.put(f"{url}/{path}", json=body).status_code == status
        shared = other.get(url)
        assert shared.json()["packing"] is None
        assert "Secret snacks" not in shared.text


def test_packing_lists_have_limits_and_are_deleted(client, trip, db):
    url = f"/api/trips/{trip[1]}"
    for bad in ([{"name": ""}], [{"name": "x" * 81}], [{"name": "x"}] * 81):
        assert client.put(
            f"{url}/packing", json={"items": bad}).status_code == 422
    # An emptied list stays empty, which isn't the same as never changed.
    assert client.get(url).json()["packing"] is None
    client.put(f"{url}/packing", json={"items": []})
    assert client.get(url).json()["packing"] == []
    client.delete(url)
    assert db.query("SELECT COUNT(*) FROM trip_packing") == [(0,)]


def test_deleting_an_account_deletes_its_packing_list(client, trip, db):
    client.put(f"/api/trips/{trip[1]}/packing", json={"items": []})
    client.delete("/api/me")
    assert db.query("SELECT COUNT(*) FROM trip_packing") == [(0,)]


PLAN = {
    "extracted_requirements": {"destination": "Bali", "travelers": 2, "days": 3},
    "budget_report": {"user_budget": 60000, "estimated_trip_cost": 50000,
                      "flight_cost": 24000, "hotel_cost": 4000,
                      "food_cost": 10000, "transport_cost": 6000,
                      "activities_cost": 6000, "saving_ideas": ["Take the bus"]},
    "flight_source": "Tavily + LLM", "hotel_source": "Tavily + LLM",
    "flight_options": [
        {"airline": "One", "estimated_price": 6000},
        {"airline": "Two", "estimated_price": 20000, "round_trip": True,
         "price_estimated": True},
        {"airline": "Free", "estimated_price": 0}],
    "hotel_options": [{"hotel_name": "Inn", "price_per_night": 2000},
                      {"hotel_name": "Palace", "price_per_night": 9000}],
}


def pick(plan, kind, option):
    return choose(plan, Choice(kind=kind, option=option))


def test_the_total_follows_the_flight_and_hotel_chosen():
    plan = pick(PLAN, "flight", 1)
    budget = plan["budget_report"]
    assert budget["flight_cost"] == 40000 and budget["hotel_cost"] == 4000
    assert budget["estimated_trip_cost"] == 66000
    assert budget["budget_status"] == "Over Budget"
    assert budget["optimization_suggestions"] == ["Take the bus"]
    assert ("the Two fare you chose, ₹20,000 return (an AI estimate), "
            "for 2 travellers" in budget["budget_reason"])

    # The second choice keeps the first, and both can be undone.
    plan = pick(plan, "hotel", 1)
    assert plan["chosen"] == {"flight": 1, "hotel": 1}
    assert plan["budget_report"]["estimated_trip_cost"] == 80000
    assert "Palace, as you chose, ₹9,000" in plan["budget_report"]["budget_reason"]
    plan = pick(pick(plan, "hotel", 0), "flight", 0)
    assert plan["budget_report"]["estimated_trip_cost"] == 50000
    assert "chosen" not in PLAN


def test_options_without_a_real_price_cant_be_chosen():
    for plan, kind, option in (
        (PLAN, "flight", 2), (PLAN, "flight", 3), ({}, "hotel", 0),
        ({**PLAN, "hotel_source": "Dummy"}, "hotel", 0),
    ):
        with pytest.raises(CantEdit):
            pick(plan, kind, option)


def test_a_choice_through_the_api(client, trip):
    url = f"/api/trips/{trip[1]}/choice"
    plan = client.put(url, json={"kind": "hotel", "option": 0}).json()["plan"]
    assert plan["chosen"] == {"hotel": 0}
    for bad in ({"kind": "train", "option": 0}, {"kind": "hotel", "option": 9},
                {"kind": "hotel", "option": -1}):
        assert client.put(url, json=bad).status_code == 422


def test_edits_at_the_same_moment_are_both_kept(db):
    store = TripStore(db)
    trip_id = store.save_trip("asha", {"n": 0})
    interrupted = []

    def change(plan):
        if not interrupted:
            interrupted.append(True)
            store.change_plan(trip_id, lambda p: {**p, "other": 1})
        return {**plan, "mine": 1}

    assert store.change_plan(trip_id, change) == {"n": 0, "other": 1, "mine": 1}
    assert store.get_trip(trip_id) == {"n": 0, "other": 1, "mine": 1}

    def always_late(plan):
        store.change_plan(trip_id, lambda p: {**p, "n": p["n"] + 1})
        return {**plan, "lost": 1}

    assert store.change_plan(trip_id, always_late) is None
    assert "lost" not in store.get_trip(trip_id)


def unfold(text):
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    assert "\n" not in text.replace("\r\n", "")
    return text.replace("\r\n ", "")


def test_the_calendar_has_a_whole_day_event_for_each_day():
    plan = {"extracted_requirements": {
        "destination": "Bali", "depart_date": "2027-02-28", "days": 2},
        "itinerary": [
            {"day": 1, "lunch": "Nasi campur; rice, tempeh\\tofu",
             "dinner": "Café " * 30, "places": ["Ubud", "Tanah Lot"]},
            {"day": 2, "breakfast": "Fruit"}]}
    raw = build_calendar(plan, "secret-trip-id")
    text = unfold(raw)
    assert text.count("BEGIN:VEVENT") == text.count("END:VEVENT") == 2
    assert "DTSTART;VALUE=DATE:20270228\r\nDTEND;VALUE=DATE:20270301" in text
    assert "DTSTART;VALUE=DATE:20270301" in text
    assert "SUMMARY:Day 2 in Bali" in text
    assert "Nasi campur\\; rice\\, tempeh\\\\tofu\\n" in text
    assert "Places: Ubud\\, Tanah Lot" in text
    # Importing twice updates the same events; the trip's key stays secret.
    uids = re.findall("UID:(.+)\r", text)
    assert len(set(uids)) == 2 and "secret" not in text
    assert uids == re.findall(
        "UID:(.+)\r", unfold(build_calendar(plan, "secret-trip-id")))
    assert build_calendar({"itinerary": [{"day": 1}]}, "x") is None
    assert build_calendar(None, "x") is None


def test_calendars_need_dates_and_work_for_shared_trips(client, site, trip):
    assert client.get(f"/api/trips/{trip[1]}/calendar").status_code == 409
    leave = (date.today() + timedelta(30)).isoformat()
    run_id = client.post("/api/runs", json={
        "query": "Goa", "details": {"depart_date": leave}}).json()["run_id"]
    read_stream(client, run_id)
    trip_id = client.post(
        "/api/trips", json={"run_id": run_id}).json()["trip_id"]
    for browser, url in ((client, f"/api/runs/{run_id}/calendar"),
                         (site.browser(), f"/api/trips/{trip_id}/calendar")):
        reply = browser.get(url)
        assert reply.headers["content-type"] == "text/calendar; charset=utf-8"
        assert leave.replace("-", "") in reply.text
