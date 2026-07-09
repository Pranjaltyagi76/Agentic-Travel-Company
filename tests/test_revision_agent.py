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
        "visa": False, "weather": False}
    # a destination change re-runs everything
    assert all(ra._decide_reruns({"destination": "Bali"}).values())
    assert ra._decide_reruns({"hotel_preference": "budget"})["hotel"] is True


def test_revision_agent_updates_and_reruns(monkeypatch):
    monkeypatch.setattr(ra, "interpret_revision",
                        lambda c: {"budget": 30000, "reduce_budget": True})
    monkeypatch.setattr(ra, "budget_agent",
                        lambda s: {"budget_report": {"budget_status": "Within Budget"}})
    monkeypatch.setattr(ra, "flight_agent",
                        lambda s: {"flight_options": [{"airline": "X", "estimated_price": 5000}],
                                   "best_flight": {}, "flight_verified": True,
                                   "flight_source": "Amadeus"})
    monkeypatch.setattr(ra, "hotel_agent",
                        lambda s: {"hotel_options": [{"hotel_name": "H"}],
                                   "best_hotel": {}, "hotel_verified": False,
                                   "hotel_source": "LLM"})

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
    # visa/weather not requested -> not re-run
    assert "visa_report" not in out and "weather_report" not in out
