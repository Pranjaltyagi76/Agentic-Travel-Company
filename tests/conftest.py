"""Fixtures that need the agents (see also the root conftest.py)."""

import json

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver

import agents.budget_agent as budget
import backend.main as main
import agents.critic_agent as critic
import agents.planner_agent as planner
import tools.currency as currency
import tools.deals_tool as deals
import tools.flight_tool as flight
import tools.hotel_tool as hotel
import tools.itinerary_tool as itinerary
import tools.tool_manager as tool_manager_module
import tools.visa_tool as visa
import tools.weather_tool as weather
from backend.accounts import SESSION_COOKIE, AccountStore, GoogleConfig
from backend.limits import Limits
from backend.run_service import RunService
from config.database import SQLiteDatabase
from graph.workflow import graph
from memory.trip_store import TripStore
from tools.cache import TTLCache
from tools.tool_response import ToolResponse

# One reply that satisfies every prompt in the app.
REPLY = {
    "destination": "Goa", "origin": "Mumbai", "depart_date": "", "days": 1,
    "budget": 1000, "travelers": 1, "interests": [],
    "estimated_trip_cost": 5000, "reason": "r", "suggestions": ["Go by train"],
    "flights": [{"airline": "A", "estimated_price": 5000, "currency": "INR"}],
    "hotels": [{"hotel_name": "H", "price_per_night": 2000, "currency": "INR",
                "rating": 4}],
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

    def raise_for_status(self):
        pass

    def json(self):
        return {"main": {"temp": 30, "humidity": 50},
                "weather": [{"main": "Clear"}], "wind": {"speed": 2}}


@pytest.fixture(autouse=True)
def no_live_rates(monkeypatch):
    """Convert with the built-in exchange rates, not today's."""
    monkeypatch.setattr(currency, "_rates_until", float("inf"))
    monkeypatch.setattr(currency, "_rates", currency.PER_RUPEE)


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
    monkeypatch.setattr(weather, "find_place", lambda query: None)
    monkeypatch.setattr(tool_manager_module, "cache", TTLCache(SQLiteDatabase(":memory:")))
    return main, light


# ── The HTTP API, with accounts ──────────────────────────────────────────

GOOGLE = GoogleConfig("client-id", "client-secret", "http://localhost:3000")


@pytest.fixture
def site(db, stub_agents, monkeypatch):
    """The API, plus a way to get a browser signed in as someone."""
    monkeypatch.setattr(main, "POLL_SECONDS", 0.01)
    travel_graph = graph.compile(
        checkpointer=MemorySaver(), interrupt_before=["human_agent"])
    accounts = AccountStore(db)
    limits = Limits(db, trips=50, changes=50, daily_calls=10_000)
    trips = TripStore(db)
    service = RunService(db, travel_graph)
    # Plans start when a test opens their stream, not by themselves.
    jobs = SimpleNamespace(woken=0)
    jobs.wake = lambda: setattr(jobs, "woken", jobs.woken + 1)
    app = main.create_app(
        service, trips, db, GOOGLE, accounts, limits, jobs)

    def browser(google_id=None):
        client = TestClient(app)
        if google_id:
            user = accounts.upsert_user(
                google_id, f"{google_id}@example.com", google_id.title())
            client.cookies.set(SESSION_COOKIE, accounts.new_session(user))
        return client

    return SimpleNamespace(app=app, accounts=accounts, limits=limits,
                           service=service, trips=trips, jobs=jobs, browser=browser)


@pytest.fixture
def client(site):
    return site.browser("asha")
