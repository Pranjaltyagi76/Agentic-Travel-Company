"""Flight/hotel tool contract: success + verified reflect data quality."""

import tools.flight_tool as ft
import tools.hotel_tool as ht
from tools.tool_response import ToolResponse


class _Amadeus:
    """Configured client returning real-shaped data."""
    configured = True

    def search_flights(self, **k):
        return [{"destination": k["destination"], "airline": "IndiGo",
                 "departure": "08:00", "arrival": "10:30",
                 "estimated_price": 6500}]

    def search_hotels(self, **k):
        return [{"hotel_name": "Taj", "location": "GOI",
                 "price_per_night": 4000, "rating": 4.5}]


class _Off:
    configured = False

    def search_flights(self, **k):
        return []

    def search_hotels(self, **k):
        return []


class _BadLLM:
    def invoke(self, prompt):
        raise RuntimeError("llm down")


def test_amadeus_source_is_verified(monkeypatch):
    monkeypatch.setattr(ft, "amadeus_client", _Amadeus())
    monkeypatch.setattr(ht, "amadeus_client", _Amadeus())
    fr = ft.FlightTool().run({"destination": "Goa", "travelers": 1, "days": 3})
    hr = ht.HotelTool().run({"destination": "Goa", "travelers": 1, "days": 3})
    assert fr.source == "Amadeus" and fr.success and fr.metadata["verified"] is True
    assert hr.source == "Amadeus" and hr.success and hr.metadata["verified"] is True


def test_total_failure_returns_success_false(monkeypatch):
    monkeypatch.setattr(ft, "amadeus_client", _Off())
    monkeypatch.setattr(ht, "amadeus_client", _Off())
    monkeypatch.setattr(
        "tools.tavily_tools.TavilyTool.run",
        lambda self, **k: ToolResponse(success=False, tool_name="Tavily",
                                       source="stub", data=None),
    )
    monkeypatch.setattr(ft, "llm", _BadLLM())
    monkeypatch.setattr(ht, "llm", _BadLLM())

    fr = ft.FlightTool().run({"destination": "Goa", "travelers": 1, "days": 3})
    hr = ht.HotelTool().run({"destination": "Goa", "travelers": 1, "days": 3})
    # Genuine failure: success False, unverified, but placeholder data present.
    assert fr.success is False and fr.metadata["verified"] is False and fr.data
    assert hr.success is False and hr.metadata["verified"] is False and hr.data
