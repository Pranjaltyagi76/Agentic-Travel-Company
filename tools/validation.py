"""Schema validation guardrails for tool / LLM output.

LLMs and scraped search results return messy, partially-malformed JSON. These
Pydantic models coerce and validate that output so a tool only reports success
on *valid* data. Invalid entries are dropped rather than crashing the pipeline.

Usage:
    flights = validate_flights(raw_list)   # -> list[dict], only valid rows
    weather = validate_weather(raw_dict)   # -> dict or None
"""

import re

from pydantic import BaseModel, field_validator, ConfigDict


def coerce_price(value):
    """Turn '₹1,234', '$99', 1234.5, '' -> int (0 if unparseable)."""
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    cleaned = (
        str(value)
        .replace(",", "")
        .replace("₹", "")
        .replace("$", "")
        .replace("€", "")
        .strip()
    )
    try:
        return int(float(cleaned))
    except (TypeError, ValueError):
        return 0


def return_fare(flight):
    """What one adult pays to go and come back."""
    fare = flight.get("estimated_price") or 0
    return fare if flight.get("round_trip") else fare * 2


class FlightOption(BaseModel):
    model_config = ConfigDict(extra="ignore")

    destination: str = ""
    airline: str = "Unknown"
    departure: str = "N/A"
    arrival: str = "N/A"
    estimated_price: int = 0
    # Whether the price covers coming back too. Older plans don't say: they
    # only had one-way fares.
    round_trip: bool = False
    price_estimated: bool = False

    @field_validator("estimated_price", mode="before")
    @classmethod
    def _price(cls, v):
        return coerce_price(v)

    @field_validator("airline", "departure", "arrival", mode="before")
    @classmethod
    def _nonempty_str(cls, v):
        v = ("" if v is None else str(v)).strip()
        return v or "Unknown"


class HotelOption(BaseModel):
    model_config = ConfigDict(extra="ignore")

    hotel_name: str = "Unknown"
    location: str = ""
    price_per_night: int = 0
    price_estimated: bool = False
    rating: float = 0.0
    rating_estimated: bool = False

    @field_validator("price_per_night", mode="before")
    @classmethod
    def _price(cls, v):
        return coerce_price(v)

    @field_validator("rating", mode="before")
    @classmethod
    def _rating(cls, v):
        # Written with its scale: "9.4/10", "4.5 out of 5", "87%".
        scaled = re.match(
            r"\s*(\d+(?:\.\d+)?)\s*(?:(?:/|out of)\s*(\d+)|%)", str(v))
        if scaled:
            r, scale = float(scaled[1]), int(scaled[2] or 100)
            return round(min(5.0, r / scale * 5), 2) if scale else 0.0
        try:
            r = float(v)
        except (TypeError, ValueError):
            return 0.0
        # Sites rate out of 5, 10 or 100, and models sometimes return a
        # fraction. Bring them all to a 0-5 scale.
        if 0 < r <= 1:
            r *= 5
        elif 5 < r <= 10:
            r /= 2
        elif 10 < r <= 100:
            r /= 20
        return round(max(0.0, min(5.0, r)), 2)


class WeatherReport(BaseModel):
    # allow extras so real fields like humidity / wind_speed survive.
    model_config = ConfigDict(extra="allow")

    destination: str = ""
    temperature: str = ""
    condition: str = ""
    travel_advice: str = ""


class VisaReport(BaseModel):
    model_config = ConfigDict(extra="ignore")

    destination: str = ""
    visa_required: bool = True
    processing_days: int = 0
    visa_type: str = ""
    remarks: str = ""

    @field_validator("visa_required", mode="before")
    @classmethod
    def _bool(cls, v):
        if isinstance(v, str):
            return v.strip().lower() in ("true", "yes", "1", "required")
        return bool(v)

    @field_validator("processing_days", mode="before")
    @classmethod
    def _days(cls, v):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return 0


class DealOffer(BaseModel):
    model_config = ConfigDict(extra="ignore")

    platform: str = "Unknown"
    title: str = "Travel Offer"
    coupon: str = ""
    description: str = ""
    expiry: str = ""
    url: str = ""


class ItineraryDay(BaseModel):
    model_config = ConfigDict(extra="ignore")

    day: int = 1
    breakfast: str = ""
    morning_activity: str = ""
    lunch: str = ""
    afternoon_activity: str = ""
    dinner: str = ""
    places: list = []

    @field_validator("day", mode="before")
    @classmethod
    def _day(cls, v):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return 1

    @field_validator("places", mode="before")
    @classmethod
    def _places(cls, v):
        if isinstance(v, list):
            return [str(p) for p in v if p]
        return []


def _validate_list(model, data, require_price_field=None):
    """Coerce each item through `model`; drop items that fail validation.

    If `require_price_field` is given, rows whose price is <= 0 are dropped
    (a 0-price flight/hotel is treated as invalid, not real data).
    """
    if not isinstance(data, list):
        return []
    valid = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            obj = model(**item)
        except Exception:
            continue
        row = obj.model_dump()
        if require_price_field and row.get(require_price_field, 0) <= 0:
            continue
        valid.append(row)
    return valid


def validate_flights(data):
    return _validate_list(FlightOption, data, require_price_field="estimated_price")


def validate_hotels(data):
    return _validate_list(HotelOption, data, require_price_field="price_per_night")


def validate_weather(data):
    if not isinstance(data, dict):
        return None
    try:
        return WeatherReport(**data).model_dump()
    except Exception:
        return None


def validate_visa(data):
    if not isinstance(data, dict):
        return None
    try:
        return VisaReport(**data).model_dump()
    except Exception:
        return None


def validate_deals(data):
    """Accepts a list of offers or a {'offers': [...]} dict; returns a list."""
    if isinstance(data, dict):
        data = data.get("offers", [])
    return _validate_list(DealOffer, data)


def validate_itinerary(data):
    return _validate_list(ItineraryDay, data)
