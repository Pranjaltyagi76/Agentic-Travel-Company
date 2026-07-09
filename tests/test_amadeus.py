"""Amadeus client: normalisers, fail-soft, and mocked search."""

from tools.amadeus_client import (
    AmadeusClient,
    _normalize_flights,
    _normalize_hotels,
)


FLIGHT_PAYLOAD = {
    "dictionaries": {"carriers": {"6E": "INDIGO", "AI": "AIR INDIA"}},
    "data": [
        {"itineraries": [{"segments": [
            {"carrierCode": "6E",
             "departure": {"at": "2026-08-05T08:30:00"},
             "arrival": {"at": "2026-08-05T10:45:00"}}]}],
         "price": {"grandTotal": "6543.00"}},
        {"itineraries": [{"segments": [
            {"carrierCode": "AI", "departure": {"at": "2026-08-05T14:00:00"}},
            {"carrierCode": "AI", "arrival": {"at": "2026-08-05T19:30:00"}}]}],
         "price": {"grandTotal": "8120.50"}},
    ],
}

HOTEL_PAYLOAD = {
    "data": [
        {"hotel": {"name": "Taj Goa", "cityCode": "GOI", "rating": "5"},
         "offers": [{"price": {"total": "12000.00"}}]},
        {"hotel": {"name": "Budget Inn"},
         "offers": [{"price": {"total": "6000"}}]},
    ]
}


def test_normalize_flights_multi_segment_and_carrier_names():
    out = _normalize_flights(FLIGHT_PAYLOAD, "Goa", 3)
    assert out[0]["airline"] == "INDIGO"
    assert out[0]["estimated_price"] == 6543
    # arrival taken from the LAST segment on a multi-segment itinerary
    assert out[1]["airline"] == "AIR INDIA"
    assert out[1]["arrival"] == "2026-08-05T19:30:00"


def test_normalize_hotels_per_night_and_defaults():
    out = _normalize_hotels(HOTEL_PAYLOAD, "Goa", nights=3, limit=3)
    assert out[0] == {
        "hotel_name": "Taj Goa", "location": "GOI",
        "price_per_night": 4000, "rating": 5.0,
    }
    assert out[1]["location"] == "Goa"   # missing cityCode -> destination
    assert out[1]["rating"] == 0.0


def test_eur_prices_converted_to_inr():
    # Amadeus test env returns EUR; a EUR 90/night hotel must not show as 90 INR.
    eur = {"data": [{"hotel": {"name": "Premiere Classe"},
                     "offers": [{"price": {"currency": "EUR", "total": "540.00"}}]}]}
    out = _normalize_hotels(eur, "Paris", nights=6, limit=1)
    assert out[0]["price_per_night"] == 8100   # 540 EUR * 90 / 6 nights

    eur_flight = {"data": [{"itineraries": [{"segments": [
        {"carrierCode": "AF", "departure": {"at": "x"}, "arrival": {"at": "y"}}]}],
        "price": {"currency": "EUR", "grandTotal": "300.00"}}]}
    fout = _normalize_flights(eur_flight, "Paris", 1)
    assert fout[0]["estimated_price"] == 27000  # 300 EUR * 90


def test_unconfigured_is_failsoft():
    c = AmadeusClient(api_key=None, api_secret=None)
    assert c.configured is False
    assert c.search_flights("Goa") == []
    assert c.search_hotels("Goa") == []


def test_configured_search_with_mocked_http():
    c = AmadeusClient(api_key="k", api_secret="s")
    c._get_token = lambda: "tok"
    routes = {
        "/v1/reference-data/locations": {"data": [{"iataCode": "GOI"}]},
        "/v2/shopping/flight-offers": FLIGHT_PAYLOAD,
        "/v1/reference-data/locations/hotels/by-city":
            {"data": [{"hotelId": "H1"}, {"hotelId": "H2"}]},
        "/v3/shopping/hotel-offers": HOTEL_PAYLOAD,
    }
    c._get = lambda path, params: routes[path]
    assert len(c.search_flights("Goa", origin="Delhi", adults=2)) == 2
    assert len(c.search_hotels("Goa", nights=3, adults=2)) == 2
