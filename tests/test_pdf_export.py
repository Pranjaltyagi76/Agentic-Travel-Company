"""PDF export of the travel plan."""

import zlib
import re

from backend.pdf_export import build_travel_pdf, pdf_filename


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
    "budget_report": {"user_budget": 40000, "estimated_trip_cost": 46500,
                      "flight_cost": 26000, "hotel_cost": 12000,
                      "food_cost": 5000, "transport_cost": 2000,
                      "activities_cost": 1500,
                      "budget_reason": "Flights & hotels <cheapest found>"},
    "critic_report": {"weaknesses": ["Day 2 is rushed"],
                      "recommendations": ["Add a beach day"]},
    "deals_report": {"offers": [
        {"platform": "Example", "title": "10% off", "coupon": "GOA10",
         "url": "https://www.example.com/goa"},
        {"platform": "NoSource", "title": "Made up", "url": ""}]},
}


def test_full_state_produces_valid_pdf():
    pdf = build_travel_pdf(_FULL_STATE)
    assert pdf[:4] == b"%PDF"
    assert len(pdf) > 2000


def test_pdf_marks_guessed_hotel_details():
    hotel = _FULL_STATE["hotel_options"][0]
    assert "AI estimate" not in _text(build_travel_pdf(_FULL_STATE))
    guessed = {**hotel, "price_estimated": True, "rating_estimated": True}
    text = _text(build_travel_pdf({**_FULL_STATE, "hotel_options": [guessed]}))
    assert text.count("AI estimate") == 2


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


def _text(pdf):
    """The words on the pages, from reportlab's compressed content streams."""
    words = []
    for stream in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.S):
        try:
            data = zlib.decompress(stream)
        except zlib.error:
            # reportlab wraps streams in ASCII85 by default
            import base64
            data = zlib.decompress(base64.a85decode(stream.strip(), adobe=True))
        words += re.findall(rb"\((.*?)\) Tj", data)
    return " ".join(w.decode("latin-1") for w in words)


def test_pdf_follows_the_plan_page():
    text = _text(build_travel_pdf(_FULL_STATE))
    for expected in ("5 days in Goa", "Rs 46,500", "Rs 6,500 over your",
                     "Rs 40,000 budget", "Day by day", "Baga Beach",
                     "Sea View", "Rs 3,000 a night", "Not needed",
                     "Day 2 is rushed", "Offers we found", "Code GOA10",
                     "example.com", "Nothing has been booked"):
        assert expected in text, expected
    assert "Made up" not in text           # an offer without a source page
    assert "Flights & hotels < cheapest found >" in text   # escaped, not markup


def test_filename_is_safe():
    assert pdf_filename(_FULL_STATE) == "travel-plan-5-days-in-goa.pdf"
    weird = {"extracted_requirements": {"destination": 'Côte "d\'Azur"/..'}}
    assert pdf_filename(weird) == "travel-plan-trip-to-c-te-d-azur.pdf"
    assert pdf_filename(None) == "travel-plan-your-trip.pdf"


def test_text_the_fonts_cant_draw_is_swapped():
    from backend.pdf_export import _clean
    assert _clean("street\u2011food for \u20b9500") == "street-food for Rs 500"
    assert _clean("Café – “quoted” · 5…") == "Café – “quoted” · 5…"
    assert _clean("Mahal \u0939\u0935\u093e") == "Mahal "
    text = _text(build_travel_pdf({"weather_report": {"temperature": "19.62°C",
                                                      "condition": "haze"}}))
    assert "20°C, Haze" in text.replace("\\260", "°")


def test_pdf_marks_guessed_fares():
    flight = {**_FULL_STATE["flight_options"][0], "price_estimated": True}
    text = _text(build_travel_pdf({**_FULL_STATE, "flight_options": [flight]}))
    assert text.count("AI estimate") == 1


def test_pdf_says_what_kind_of_weather_it_is():
    def words(**weather):
        return _text(build_travel_pdf({"weather_report": {
            "temperature": "24 to 31°C", "condition": "dry", "place": "Denpasar",
            "start": "2027-01-10", "end": "2027-01-14", **weather}}))

    forecast = words(kind="forecast")
    assert "Weather forecast" in forecast and "Open-Meteo.com" in forecast
    assert "For Denpasar, 10 January 2027 to 14 January 2027" in forecast
    assert "in the last 5 years" in words(kind="usual", years=5)
    assert "AI estimate for Denpasar" in words(kind="estimate")
    assert "Weather today" in words(kind="now")
