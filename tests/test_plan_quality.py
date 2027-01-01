"""Plan details that once came out wrong: food, costs, review and offers."""

from datetime import date

from agents.budget_agent import reconcile_budget
from agents.critic_agent import _itinerary_text
from tools.deals_tool import check_offers
from tools.itinerary_tool import ItineraryTool, _food_rule


def test_food_preference_reaches_the_day_plan(monkeypatch):
    prompts = []
    monkeypatch.setattr(
        "tools.itinerary_tool.invoke_llm_json",
        lambda llm, prompt: prompts.append(prompt) or {"itinerary": []})
    ItineraryTool().run({"destination": "Bali", "days": 2,
                         "food_preference": "vegetarian"})
    assert "must suit a vegetarian diet" in prompts[0]
    assert _food_rule("") == ""


def test_food_preference_is_part_of_the_cache_key():
    tool = ItineraryTool()
    veg = tool.cache_params({"destination": "Bali", "food_preference": "Veg"})
    other = tool.cache_params({"destination": "Bali"})
    assert veg != other


BUDGET = {
    "user_budget": 45000, "estimated_trip_cost": 40000,
    "flight_cost": 18000, "hotel_cost": 12000, "food_cost": 4000,
    "transport_cost": 3200, "activities_cost": 2800,
    "saving_ideas": ["Take the train"],
}


def test_costs_use_the_flights_and_hotels_listed():
    report = reconcile_budget(
        {**BUDGET, "user_budget": 50000}, {"travelers": 2, "days": 3},
        [{"estimated_price": 7300}, {"estimated_price": 6084}],
        [{"price_per_night": 6074}, {"price_per_night": 0}])
    assert report["flight_cost"] == 6084 * 2 * 2
    assert report["hotel_cost"] == 6074 * 2         # 2 nights, 1 room
    assert report["estimated_trip_cost"] == 24336 + 12148 + 4000 + 3200 + 2800
    assert report["budget_status"] == "Within Budget"
    assert "₹6,084 each way" in report["budget_reason"]
    assert reconcile_budget(report, {"travelers": 2, "days": 3},
                            [{"estimated_price": 6084}],
                            [{"price_per_night": 6074}]) == report


def test_the_total_says_when_the_hotel_price_is_a_guess():
    hotels = [{"price_per_night": 5000, "price_estimated": True},
              {"price_per_night": 6000}]
    reason = reconcile_budget(BUDGET, {"days": 3}, [], hotels)["budget_reason"]
    assert "₹5,000 a night (an AI estimate) for 2 nights" in reason
    del hotels[0]
    reason = reconcile_budget(BUDGET, {"days": 3}, [], hotels)["budget_reason"]
    assert "estimate)" not in reason


def test_real_prices_can_put_a_trip_over_budget():
    report = reconcile_budget(
        BUDGET, {"travelers": 3, "days": 4},
        [{"estimated_price": 9000}], [{"price_per_night": 5000}])
    assert report["hotel_cost"] == 5000 * 3 * 2     # 3 nights, 2 rooms
    assert report["budget_status"] == "Over Budget"
    assert report["optimization_suggestions"] == ["Take the train"]


def test_costs_stay_estimates_without_prices():
    assert reconcile_budget(BUDGET, {}, [], []) == BUDGET
    assert reconcile_budget({}, {}, [{"estimated_price": 5}], []) == {}


def test_the_reviewer_sees_every_day():
    text = _itinerary_text([
        {"day": 1, "morning_activity": "Boat ride on Lake Pichola",
         "dinner": "Ambrai"},
        {"day": 2, "lunch": "x" * 500},
        "junk",
    ])
    assert text.splitlines()[0] == "Day 1: Boat ride on Lake Pichola | Ambrai"
    assert text.splitlines()[1] == "Day 2: " + "x" * 159 + "…"
    assert _itinerary_text(None) == "None"


RESULTS = [
    {"url": "https://example.com/goa", "title": "Goa hotel sale",
     "content": "Use code GOA20 for 20% off. Offer ends 31 March 2027."},
    {"url": "https://example.org/old", "title": "Old sale",
     "content": "Code OLD10 valid until 4 February 2026."},
    {"url": "javascript:alert(1)", "title": "Bad", "content": "SAVE"},
]


def test_offers_keep_only_what_the_page_says():
    offers = check_offers({"offers": [
        {"source": 1, "platform": "Example", "title": "20% off",
         "coupon": "GOA20", "expiry": "31 March 2027"},
        {"source": 1, "platform": "Example", "title": "Made up",
         "coupon": "FAKE50", "expiry": "Ongoing"},
        {"source": 2, "title": "Expired", "coupon": "OLD10",
         "expiry": "4 February 2026"},
        {"source": 3, "title": "Unsafe link"},
        {"source": 9, "title": "No such result"},
        {"title": "No source"},
    ]}, RESULTS, today=date(2026, 12, 26))
    assert [(o["title"], o["coupon"], o["expiry"]) for o in offers] == [
        ("20% off", "GOA20", "31 March 2027"),
        ("Made up", "", ""),
    ]
    assert offers[0]["url"] == "https://example.com/goa"
    assert check_offers(None, RESULTS) == []


def test_the_total_says_when_the_fare_is_a_guess():
    flights = [{"estimated_price": 9000, "round_trip": True,
                "price_estimated": True}]
    reason = reconcile_budget(BUDGET, {"days": 3}, flights, [])["budget_reason"]
    assert "₹9,000 return (an AI estimate), for 1 traveller" in reason
    del flights[0]["price_estimated"]
    reason = reconcile_budget(BUDGET, {"days": 3}, flights, [])["budget_reason"]
    assert "₹9,000 return, for 1 traveller" in reason
