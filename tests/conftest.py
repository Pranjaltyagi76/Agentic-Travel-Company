"""Fixtures that need the agents (see also the root conftest.py)."""

import json

import pytest

import agents.budget_agent as budget
import agents.critic_agent as critic
import agents.planner_agent as planner
import tools.deals_tool as deals
import tools.flight_tool as flight
import tools.hotel_tool as hotel
import tools.itinerary_tool as itinerary
import tools.tool_manager as tool_manager_module
import tools.visa_tool as visa
import tools.weather_tool as weather
from config.database import SQLiteDatabase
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
def stub_agents(monkeypatch):
    """Run the real agents without a network; returns the two fake LLMs."""
    main, light = _CountingLLM(), _CountingLLM()
    for module in MAIN:
        monkeypatch.setattr(module, "llm", main)
    for module in LIGHT:
        monkeypatch.setattr(module, "llm", light)
    monkeypatch.setattr(
        "tools.tavily_tools.TavilyTool.run",
        lambda self, **k: ToolResponse(
            success=True, tool_name="Tavily", source="stub",
            data={"results": [
                {"title": "T", "content": "C", "url": "https://example.com"}]}),
    )
    monkeypatch.setattr(weather, "OPENWEATHER_API_KEY", "k")
    monkeypatch.setattr(weather.requests, "get", lambda *a, **k: _Weather())
    monkeypatch.setattr(tool_manager_module, "cache", TTLCache(SQLiteDatabase(":memory:")))
    return main, light
