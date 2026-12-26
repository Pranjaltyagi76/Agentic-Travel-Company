"""How many LLM calls a trip costs.

The free tier allows 100 requests a day per model, so an extra call per trip
directly lowers how many trips the app can serve. These tests make that a
deliberate decision instead of an accident.
"""

import json

import pytest
from langgraph.checkpoint.memory import MemorySaver

import agents.budget_agent as budget
import agents.critic_agent as critic
import agents.planner_agent as planner
import agents.supervisor_agent as supervisor
import tools.deals_tool as deals
import tools.flight_tool as flight
import tools.hotel_tool as hotel
import tools.itinerary_tool as itinerary
import tools.tool_manager as tool_manager_module
import tools.visa_tool as visa
import tools.weather_tool as weather
from config.database import SQLiteDatabase
from graph.workflow import graph
from tools.cache import TTLCache
from tools.tool_response import ToolResponse

# One reply that satisfies every prompt in the app.
REPLY = {
    "destination": "Goa", "origin": "Mumbai", "depart_date": "", "days": 1,
    "budget": 1000, "travelers": 1, "interests": [],
    "estimated_trip_cost": 5000, "reason": "r", "suggestions": ["Go by train"],
    "flights": [{"airline": "A", "estimated_price": 100}],
    "hotels": [{"hotel_name": "H", "price_per_night": 100, "rating": 4}],
    "offers": [{"platform": "P", "title": "T"}],
    "itinerary": [{"day": 1}],
    "visa_required": False,
    "critic_score": 70, "critic_verdict": "WARNING", "recommendations": ["R"],
}

MAIN = (planner, budget, itinerary, critic)
LIGHT = (flight, hotel, visa, deals, weather)


class _CountingLLM:
    def __init__(self):
        self.calls = 0

    def invoke(self, prompt):
        self.calls += 1
        return type("R", (), {"content": json.dumps(REPLY)})()


class _Weather:
    status_code = 200

    def json(self):
        return {"main": {"temp": 30, "humidity": 50},
                "weather": [{"main": "Clear"}], "wind": {"speed": 2}}


@pytest.fixture
def run_trip(monkeypatch):
    main, light = _CountingLLM(), _CountingLLM()
    for module in MAIN:
        monkeypatch.setattr(module, "llm", main)
    for module in LIGHT:
        monkeypatch.setattr(module, "llm", light)
    monkeypatch.setattr(
        "tools.tavily_tools.TavilyTool.run",
        lambda self, **k: ToolResponse(
            success=True, tool_name="Tavily", source="stub",
            data={"results": [{"title": "T", "content": "C"}]}),
    )
    monkeypatch.setattr(weather, "OPENWEATHER_API_KEY", "k")
    monkeypatch.setattr(weather.requests, "get", lambda *a, **k: _Weather())
    monkeypatch.setattr(tool_manager_module, "cache", TTLCache(SQLiteDatabase(":memory:")))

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
