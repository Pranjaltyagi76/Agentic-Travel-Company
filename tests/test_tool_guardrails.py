"""Flight/hotel tool contract: success + verified reflect data quality."""

import json

import pytest

import tools.flight_tool as ft
import tools.hotel_tool as ht
from tools.tavily_tools import search_context
from tools.tool_response import ToolResponse

REQUIREMENTS = {"destination": "Goa", "origin": "Mumbai", "days": 3}


class _FakeLLM:
    """Replies with the given payload and records the prompts it was sent."""

    def __init__(self, payload):
        self.payload = payload
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return type("R", (), {"content": json.dumps(self.payload)})()


class _BadLLM:
    def invoke(self, prompt):
        raise RuntimeError("llm down")


def _stub_search(monkeypatch, success=True):
    queries = []

    def run(self, query, **k):
        queries.append(query)
        return ToolResponse(
            success=success, tool_name="Tavily", source="stub",
            data={"results": [{"title": "T", "content": "C"}]} if success else None,
        )

    monkeypatch.setattr("tools.tavily_tools.TavilyTool.run", run)
    return queries


@pytest.fixture
def fake_llms(monkeypatch):
    flights = _FakeLLM({"flights": [
        {"airline": "IndiGo", "departure": "08:00", "arrival": "10:30",
         "estimated_price": "₹6,500", "currency": "INR"},
        {"airline": "No Price Air", "estimated_price": 0, "currency": "INR"},
    ]})
    hotels = _FakeLLM({"hotels": [
        {"hotel_name": "Pricey", "price_per_night": 9000, "currency": "INR", "rating": 4.8},
        {"hotel_name": "Cheap", "price_per_night": 2000, "currency": "INR", "rating": 4.0},
    ]})
    monkeypatch.setattr(ft, "llm", flights)
    monkeypatch.setattr(ht, "llm", hotels)
    return flights, hotels


def test_search_results_are_extracted_but_never_claimed_as_verified(
    monkeypatch, fake_llms
):
    _stub_search(monkeypatch)
    fr = ft.FlightTool().run(REQUIREMENTS)
    hr = ht.HotelTool().run(REQUIREMENTS)

    assert fr.success and fr.source == "Tavily + LLM"
    assert hr.success and hr.source == "Tavily + LLM"
    assert fr.metadata["verified"] is False
    assert hr.metadata["verified"] is False

    # The unpriced flight is dropped; hotels come back cheapest first.
    assert [f["estimated_price"] for f in fr.data] == [6500]
    assert fr.data[0]["destination"] == "Goa"
    assert [h["hotel_name"] for h in hr.data] == ["Cheap", "Pricey"]
    assert hr.data[0]["location"] == "Goa"


def test_prices_are_converted_here_and_impossible_ones_dropped(monkeypatch):
    _stub_search(monkeypatch)
    monkeypatch.setattr(ht, "llm", _FakeLLM({"hotels": [
        {"hotel_name": "Rupiah", "price_per_night": 3825000, "currency": "IDR",
         "rating": "9.4/10"},
        {"hotel_name": "Range", "price_per_night": "US$104-US$1,150",
         "currency": "usd"},
        # A model that calls rupiah rupees, or doesn't say, isn't believed.
        {"hotel_name": "Mislabelled", "price_per_night": 3825000, "currency": "INR"},
        {"hotel_name": "Unlabelled", "price_per_night": 4000},
        {"hotel_name": "Unknown", "price_per_night": 4000, "currency": "XYZ"},
    ]}))
    monkeypatch.setattr(ft, "llm", _FakeLLM({"flights": [
        {"airline": "Dollar Air", "estimated_price": 210, "currency": "USD"},
        {"airline": "Too Cheap Air", "estimated_price": 210, "currency": "INR"},
    ]}))

    hotels = ht.HotelTool().run(REQUIREMENTS).data
    assert [h["hotel_name"] for h in hotels] == ["Range", "Rupiah"]
    assert 8_000 < hotels[0]["price_per_night"] < 11_000
    assert 17_000 < hotels[1]["price_per_night"] < 22_000
    assert hotels[1]["rating"] == 4.7

    flights = ft.FlightTool().run(REQUIREMENTS).data
    assert [f["airline"] for f in flights] == ["Dollar Air"]
    assert 17_000 < flights[0]["estimated_price"] < 22_000


def test_guessed_hotel_prices_and_ratings_are_marked(monkeypatch):
    page = "Found: US$1,104 a night, 9.4/10. Honest and Forgetful: no details."
    monkeypatch.setattr("tools.tavily_tools.TavilyTool.run", lambda self, query, **k:
                        ToolResponse(success=True, tool_name="Tavily", source="stub",
                                     data={"results": [{"title": "T", "content": page}]}))
    monkeypatch.setattr(ht, "llm", _FakeLLM({"hotels": [
        {"hotel_name": "Forgetful", "price_per_night": 9000, "currency": "INR", "rating": 4.1},
        {"hotel_name": "Honest", "price_per_night": 9500, "currency": "INR",
         "price_estimated": True, "rating": "9.4/10", "rating_estimated": True},
        {"hotel_name": "Found", "price_per_night": 1104, "currency": "USD", "rating": "9.4/10"},
    ]}))
    marks = {h["hotel_name"]: (h["price_estimated"], h["rating_estimated"])
             for h in ht.HotelTool().run(REQUIREMENTS).data}
    assert marks == {"Forgetful": (True, True), "Honest": (True, True),
                     "Found": (False, False)}

    # Without a search, everything is an estimate.
    _stub_search(monkeypatch, success=False)
    assert all(h["price_estimated"] and h["rating_estimated"]
               for h in ht.HotelTool().run(REQUIREMENTS).data)


def test_origin_and_hotel_preference_reach_the_search(monkeypatch, fake_llms):
    queries = _stub_search(monkeypatch)
    ft.FlightTool().run(REQUIREMENTS)
    ht.HotelTool().run({**REQUIREMENTS, "hotel_preference": "luxury"})
    assert "Mumbai" in queries[0]
    assert "luxury" in queries[1]


def test_llm_estimate_is_used_when_search_is_down(monkeypatch, fake_llms):
    _stub_search(monkeypatch, success=False)
    assert ft.FlightTool().run(REQUIREMENTS).source == "LLM"
    assert ht.HotelTool().run(REQUIREMENTS).source == "LLM"


def test_total_failure_returns_success_false(monkeypatch):
    _stub_search(monkeypatch, success=False)
    monkeypatch.setattr(ft, "llm", _BadLLM())
    monkeypatch.setattr(ht, "llm", _BadLLM())

    fr = ft.FlightTool().run(REQUIREMENTS)
    hr = ht.HotelTool().run(REQUIREMENTS)
    # Genuine failure: success False, unverified, but placeholder data present.
    assert fr.success is False and fr.metadata["verified"] is False and fr.data
    assert hr.success is False and hr.metadata["verified"] is False and hr.data


def test_search_context_keeps_only_trimmed_text():
    data = {"query": "q", "results": [
        {"title": "A", "content": "x" * 5000, "score": 0.9, "id": "secret-id"},
        {"title": "B", "content": None},
    ]}
    out = search_context(data, max_chars=100)
    assert out.count("x") == 100
    assert "B" in out and "secret-id" not in out
    assert search_context(None) == ""


def test_guessed_fares_are_marked(monkeypatch):
    page = "Found Air: return from $210."
    monkeypatch.setattr("tools.tavily_tools.TavilyTool.run", lambda self, query, **k:
                        ToolResponse(success=True, tool_name="Tavily", source="stub",
                                     data={"results": [{"title": "T", "content": page}]}))
    monkeypatch.setattr(ft, "llm", _FakeLLM({"flights": [
        {"airline": "Found Air", "estimated_price": 210, "currency": "USD"},
        {"airline": "Forgetful Air", "estimated_price": 9000, "currency": "INR"},
    ]}))
    assert {f["airline"]: f["price_estimated"]
            for f in ft.FlightTool().run(REQUIREMENTS).data} == {
        "Found Air": False, "Forgetful Air": True}

    # Without a search, every fare is an estimate.
    _stub_search(monkeypatch, success=False)
    assert all(f["price_estimated"]
               for f in ft.FlightTool().run(REQUIREMENTS).data)
