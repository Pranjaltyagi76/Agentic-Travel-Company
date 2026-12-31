"""Output validation guardrails."""

from tools.validation import (
    validate_flights,
    validate_hotels,
    validate_weather,
    validate_visa,
    validate_deals,
    validate_itinerary,
)


def test_flights_coerce_price_and_drop_invalid():
    raw = [
        {"destination": "Goa", "airline": "IndiGo", "estimated_price": "₹6,500"},
        {"airline": "AirIndia", "estimated_price": "$120"},
        {"airline": "X", "estimated_price": 0},   # zero price -> dropped
        "junk",                                     # not a dict -> skipped
    ]
    out = validate_flights(raw)
    assert len(out) == 2
    assert out[0]["estimated_price"] == 6500
    assert out[1]["estimated_price"] == 120


def test_hotels_rating_rescaled_and_zero_price_dropped():
    raw = [
        {"hotel_name": "Taj", "price_per_night": "4,000", "rating": "6"},
        {"hotel_name": "X", "price_per_night": 0},
        {"price_per_night": 3000},
    ]
    out = validate_hotels(raw)
    assert len(out) == 2
    assert out[0]["rating"] == 3.0  # "6" can only be out of 10
    assert out[0]["price_per_night"] == 4000


def test_weather_valid_and_invalid():
    assert validate_weather(
        {"destination": "Goa", "temperature": "30C", "condition": "Sunny",
         "travel_advice": "x"}
    )["condition"] == "Sunny"
    assert validate_weather("bad") is None
    assert validate_weather([]) is None


def test_empty_inputs():
    assert validate_flights([]) == []
    assert validate_flights("nope") == []
    assert validate_hotels(None) == []


def test_weather_keeps_extra_fields():
    out = validate_weather(
        {"destination": "Goa", "temperature": "30C", "condition": "Sunny",
         "travel_advice": "x", "humidity": 80, "wind_speed": 5.2}
    )
    assert out["humidity"] == 80 and out["wind_speed"] == 5.2


def test_visa_coerces_bool_and_days():
    out = validate_visa(
        {"destination": "Goa", "visa_required": "no",
         "processing_days": "3", "visa_type": "eVisa"}
    )
    assert out["visa_required"] is False and out["processing_days"] == 3
    assert validate_visa("bad") is None


def test_deals_accepts_dict_or_list_and_fills_defaults():
    out = validate_deals({"offers": [{"platform": "MMT"}, "junk"]})
    assert len(out) == 1 and out[0]["coupon"] == ""
    assert validate_deals([{"platform": "X"}])[0]["platform"] == "X"


def test_itinerary_coerces_day_and_cleans_places():
    out = validate_itinerary(
        [{"day": "1", "places": ["Baga", None, "Fort"]}, 42]
    )
    assert len(out) == 1
    assert out[0]["day"] == 1 and out[0]["places"] == ["Baga", "Fort"]


def test_hotel_ratings_are_normalised_to_five():
    raw = {"9.4/10": 4.7, "8.7 / 10 from 580 reviews": 4.35, "3/5": 3.0,
           "4.5 out of 5": 4.5, "87%": 4.35, "5/0": 0.0, "4.5": 4.5,
           4.5: 4.5, 8.7: 4.35, 87: 4.35, 0.87: 4.35, 0: 0.0, "n/a": 0.0, 500: 5.0}
    for given, expected in raw.items():
        row = validate_hotels(
            [{"hotel_name": "H", "price_per_night": 1, "rating": given}])[0]
        assert row["rating"] == expected, given
