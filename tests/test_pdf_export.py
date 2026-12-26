"""PDF export of the travel plan."""

from ui.pdf_export import build_travel_pdf


_FULL_STATE = {
    "extracted_requirements": {
        "destination": "Goa", "origin": "Mumbai", "depart_date": "2026-08-05",
        "days": 5, "budget": 40000, "travelers": 2},
    "supervisor_report": {"quality_score": 90, "approval": True},
    "flight_options": [{"airline": "IndiGo", "departure": "08:00",
                        "arrival": "10:30", "estimated_price": 6500}],
    "flight_verified": True, "flight_source": "Live API",
    "hotel_options": [{"hotel_name": "Sea View", "location": "Goa",
                       "rating": 4.2, "price_per_night": 3000}],
    "hotel_verified": False, "hotel_source": "LLM",
    "weather_report": {"condition": "Sunny", "temperature": "30C",
                       "travel_advice": "Carry sunscreen"},
    "visa_report": {"visa_required": False, "visa_type": "None",
                    "remarks": "Domestic"},
    "itinerary": [{"day": 1, "morning_activity": "Baga Beach",
                   "places": ["Baga Beach", "Fort Aguada"]}],
    "deals_report": {"offers": [{"platform": "MakeMyTrip",
                                 "title": "10% off", "coupon": "WELCOME10"}]},
}


def test_full_state_produces_valid_pdf():
    pdf = build_travel_pdf(_FULL_STATE)
    assert pdf[:4] == b"%PDF"
    assert len(pdf) > 2000


def test_empty_and_none_state_do_not_crash():
    assert build_travel_pdf({})[:4] == b"%PDF"
    assert build_travel_pdf(None)[:4] == b"%PDF"


def test_partial_state_ok():
    # only requirements + itinerary, no flights/hotels
    pdf = build_travel_pdf({
        "extracted_requirements": {"destination": "Bali", "days": 3},
        "itinerary": [{"day": 1, "morning_activity": "Beach"}],
    })
    assert pdf[:4] == b"%PDF"
