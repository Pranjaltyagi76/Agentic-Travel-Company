"""How many LLM calls a trip costs.

The free tier allows 100 requests a day per model, so an extra call per trip
directly lowers how many trips the app can serve. These tests make that a
deliberate decision instead of an accident.
"""

import pytest
from langgraph.checkpoint.memory import MemorySaver

import agents.budget_agent as budget
import agents.supervisor_agent as supervisor
from graph.workflow import graph


@pytest.fixture
def run_trip(stub_agents):
    main, light = stub_agents
    app = graph.compile(
        checkpointer=MemorySaver(), interrupt_before=["human_agent"])

    def run(thread_id):
        main.calls = light.calls = 0
        state = app.invoke(
            {"user_query": "Trip to Goa"},
            {"configurable": {"thread_id": thread_id}})
        return state, main.calls, light.calls

    return run


def test_over_budget_trip_uses_eight_calls_split_evenly(run_trip):
    # Over budget is the expensive case: it used to trigger an extra call.
    state, main_calls, light_calls = run_trip("a")
    assert state["budget_report"]["budget_status"] == "Over Budget"
    assert state["budget_report"]["optimization_suggestions"] == ["Go by train"]
    assert (main_calls, light_calls) == (4, 4)


def test_second_trip_to_the_same_place_reuses_research(run_trip):
    run_trip("a")
    _, main_calls, light_calls = run_trip("b")
    # Only planning, budgeting and the critique are per-request.
    assert (main_calls, light_calls) == (3, 0)


def test_budget_falls_back_to_a_rule_on_unusable_estimates(monkeypatch):
    for bad in (None, {}, {"estimated_trip_cost": "unknown"}, []):
        monkeypatch.setattr(budget, "invoke_llm_json", lambda *a, bad=bad: bad)
        report = budget.budget_agent({
            "extracted_requirements": {"days": 2, "budget": 1000},
        })["budget_report"]
        assert report["estimated_trip_cost"] == 12000
        assert report["optimization_suggestions"] == budget.DEFAULT_SUGGESTIONS


def test_supervisor_does_not_fail_a_trip_with_no_stated_budget():
    out = supervisor.supervisor_agent({
        "extracted_requirements": {"destination": "Goa", "budget": 0},
        "budget_report": {"budget_status": "Unknown"},
        "flight_options": [{"airline": "A"}],
        "hotel_options": [{"hotel_name": "H"}],
        "visa_report": {"visa_required": False},
        "weather_report": {"condition": "Clear"},
    })
    assert out["trip_approved"] is True
    assert out["corrective_actions"] == []
