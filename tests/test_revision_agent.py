"""Graph-native revision node + routing."""

import agents.revision_agent as ra


def test_route_after_human():
    assert ra.route_after_human(
        {"human_decision": "REJECTED", "revision_count": 0}
    ) == "revision_agent"
    assert ra.route_after_human(
        {"human_decision": "APPROVED"}
    ) == "__end__"
    # guard: stop revising after MAX_REVISIONS
    assert ra.route_after_human(
        {"human_decision": "REJECTED", "revision_count": ra.MAX_REVISIONS}
    ) == "__end__"


def test_decide_reruns_by_request():
    assert ra._decide_reruns({"budget": 30000}) == {
        "budget": True, "flight": True, "hotel": True,
        "visa": False, "weather": False, "itinerary": False, "deals": True}
    # a destination change re-runs everything
    assert all(ra._decide_reruns({"destination": "Bali"}).values())
    assert ra._decide_reruns({"hotel_preference": "budget"})["hotel"] is True


def test_decide_reruns_refreshes_derived_output():
    """Itinerary/deals must not survive a change to their own inputs."""
    # Day count drives the per-day plan.
    assert ra._decide_reruns({"days": 8})["itinerary"] is True
    # Travel style changes what each day should contain.
    assert ra._decide_reruns({"travel_style": "luxury"})["itinerary"] is True
    # Budget changes which offers are worth showing.
    assert ra._decide_reruns({"reduce_budget": True})["deals"] is True
    # ...but an unrelated tweak leaves them alone.
    untouched = ra._decide_reruns({"hotel_preference": "budget"})
    assert untouched["itinerary"] is False
    assert untouched["deals"] is False


def test_revision_agent_updates_and_reruns(monkeypatch):
    monkeypatch.setattr(ra, "interpret_revision",
                        lambda c: {"budget": 30000, "reduce_budget": True})
    monkeypatch.setattr(ra, "budget_agent",
                        lambda s: {"budget_report": {"budget_status": "Within Budget"}})
    monkeypatch.setattr(ra, "flight_agent",
                        lambda s: {"flight_options": [{"airline": "X", "estimated_price": 5000}],
                                   "best_flight": {}, "flight_verified": True,
                                   "flight_source": "Live API"})
    monkeypatch.setattr(ra, "hotel_agent",
                        lambda s: {"hotel_options": [{"hotel_name": "H"}],
                                   "best_hotel": {}, "hotel_verified": False,
                                   "hotel_source": "LLM"})
    monkeypatch.setattr(ra, "deals_agent",
                        lambda s: {"deals_report": {"offers": [{"title": "10% off"}]}})

    state = {
        "extracted_requirements": {"destination": "Goa", "budget": 40000},
        "human_comments": "reduce the budget",
        "revision_count": 0,
    }
    out = ra.revision_agent(state)

    assert out["extracted_requirements"]["budget"] == 30000
    assert out["budget_report"]["budget_status"] == "Within Budget"
    assert out["flight_options"] and out["flight_verified"] is True
    assert out["hotel_source"] == "LLM"
    assert out["revision_count"] == 1
    assert out["human_decision"] == ""          # cleared for next review
    assert len(out["revision_history"]) == 1
    # a budget cut re-prices the deals too
    assert out["deals_report"]["offers"]
    # visa/weather/itinerary not affected by a budget cut -> not re-run
    assert "visa_report" not in out and "weather_report" not in out
    assert "itinerary" not in out


def test_revision_agent_refreshes_itinerary_on_destination_change(monkeypatch):
    """The regression: a new destination must not leave the old day plan."""
    monkeypatch.setattr(ra, "interpret_revision",
                        lambda c: {"destination": "Bali"})
    for name in ("budget_agent", "flight_agent", "hotel_agent",
                 "visa_agent", "weather_agent"):
        monkeypatch.setattr(ra, name, lambda s: {})
    monkeypatch.setattr(
        ra, "itinerary_agent",
        lambda s: {"itinerary": {"day_1": f"Explore "
                                          f"{s['extracted_requirements']['destination']}"}})
    monkeypatch.setattr(ra, "deals_agent",
                        lambda s: {"deals_report": {"offers": []}})

    state = {
        "extracted_requirements": {"destination": "Goa", "days": 5},
        "itinerary": {"day_1": "Explore Goa"},
        "human_comments": "go to Bali instead",
        "revision_count": 0,
    }
    out = ra.revision_agent(state)

    # The re-run agent saw the UPDATED destination, not the original one.
    assert out["itinerary"] == {"day_1": "Explore Bali"}
    assert "deals_report" in out


def test_new_dates_need_new_weather():
    assert ra._decide_reruns({"depart_date": "2027-03-10"})["weather"]
    assert ra._decide_reruns({"days": 9})["weather"]


def test_a_new_destination_forgets_the_old_town():
    from agents.revision_updater import update_requirements
    old = {"destination": "Bali", "main_town": "Denpasar"}
    assert update_requirements(old, {"destination": "Ladakh"})["main_town"] == ""
    assert update_requirements(
        old, {"destination": "Ladakh", "main_town": "Leh"})["main_town"] == "Leh"
    assert update_requirements(old, {"days": 4})["main_town"] == "Denpasar"
