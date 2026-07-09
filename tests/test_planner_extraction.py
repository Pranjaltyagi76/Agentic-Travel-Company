"""Regex fallback requirement extraction (destination/origin/days/budget)."""

from agents.planner_agent import extract_requirements


def test_destination_origin_days_budget():
    r = extract_requirements("Plan a trip to Goa from Mumbai for 5 days under 40000")
    assert r["destination"] == "Goa"
    assert r["origin"] == "Mumbai"
    assert r["days"] == 5
    assert r["budget"] == 40000


def test_origin_defaults_to_delhi():
    r = extract_requirements("7 day trip to Bali budget 1 lakh")
    assert r["destination"] == "Bali"
    assert r["origin"] == "Delhi"
    assert r["days"] == 7
    assert r["budget"] == 100000


def test_weeks_convert_to_days():
    r = extract_requirements("visit Paris for 2 weeks")
    assert r["destination"] == "Paris"
    assert r["days"] == 14


def test_origin_stripped_out_of_destination():
    r = extract_requirements("travel to Dubai from Delhi")
    assert r["destination"] == "Dubai"
    assert r["origin"] == "Delhi"
