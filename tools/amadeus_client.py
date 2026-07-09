"""Amadeus Self-Service API client for real flight & hotel data.

Free tier: create a self-service app at https://developers.amadeus.com and
put the key/secret in .env (AMADEUS_API_KEY / AMADEUS_API_SECRET). The default
host is the free TEST environment (limited but real-shaped data); set
AMADEUS_HOSTNAME=production once your app is approved for live data.

The client is deliberately fail-soft: if credentials are missing or any call
errors, the search_* methods return [] so the calling tool falls back to its
existing Tavily/LLM path. Normalisation returns dicts in the exact schema the
flight/hotel tools already use, with prices in INR.
"""

import os
import time
from datetime import datetime, timedelta

import requests


_HOSTS = {
    "test": "https://test.api.amadeus.com",
    "production": "https://api.amadeus.com"
}


class AmadeusClient:

    def __init__(self, api_key=None, api_secret=None, hostname=None, timeout=15):

        self.api_key = api_key or os.getenv("AMADEUS_API_KEY")
        self.api_secret = api_secret or os.getenv("AMADEUS_API_SECRET")
        self.base_url = _HOSTS.get(
            (hostname or os.getenv("AMADEUS_HOSTNAME") or "test").lower(),
            _HOSTS["test"]
        )
        self.timeout = timeout
        self._token = None
        self._token_expiry = 0.0

    # ── auth ──────────────────────────────────────────────────────────────
    @property
    def configured(self):
        return bool(self.api_key and self.api_secret)

    def _get_token(self):
        """Fetch/cache an OAuth2 access token (client credentials)."""
        if not self.configured:
            return None

        # Reuse the cached token until ~30s before expiry.
        if self._token and time.time() < self._token_expiry - 30:
            return self._token

        resp = requests.post(
            f"{self.base_url}/v1/security/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": self.api_key,
                "client_secret": self.api_secret
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=self.timeout
        )
        resp.raise_for_status()
        payload = resp.json()
        self._token = payload["access_token"]
        self._token_expiry = time.time() + payload.get("expires_in", 1799)
        return self._token

    def _get(self, path, params):
        token = self._get_token()
        if not token:
            return None
        resp = requests.get(
            f"{self.base_url}{path}",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            timeout=self.timeout
        )
        resp.raise_for_status()
        return resp.json()

    # ── reference data ────────────────────────────────────────────────────
    def resolve_location_code(self, name, sub_type="CITY,AIRPORT"):
        """Resolve a place name to its IATA code (e.g. 'Goa' -> 'GOI')."""
        if not name:
            return None
        try:
            data = self._get(
                "/v1/reference-data/locations",
                {"keyword": name, "subType": sub_type, "page[limit]": 5}
            )
        except Exception:
            return None
        for item in (data or {}).get("data", []):
            code = item.get("iataCode")
            if code:
                return code
        return None

    # ── flights ───────────────────────────────────────────────────────────
    def search_flights(
        self,
        destination,
        origin="Delhi",
        depart_date=None,
        adults=1,
        currency="INR",
        limit=3
    ):
        """Return up to `limit` flights as
        {destination, airline, departure, arrival, estimated_price}.
        """
        if not self.configured:
            return []

        origin_code = self.resolve_location_code(origin)
        dest_code = self.resolve_location_code(destination)
        if not origin_code or not dest_code:
            return []

        if not depart_date:
            depart_date = (
                datetime.now() + timedelta(days=30)
            ).strftime("%Y-%m-%d")

        try:
            data = self._get(
                "/v2/shopping/flight-offers",
                {
                    "originLocationCode": origin_code,
                    "destinationLocationCode": dest_code,
                    "departureDate": depart_date,
                    "adults": max(1, int(adults or 1)),
                    "currencyCode": currency,
                    "max": limit
                }
            )
        except Exception:
            return []

        return _normalize_flights(data, destination, limit)

    # ── hotels ────────────────────────────────────────────────────────────
    def search_hotels(
        self,
        destination,
        nights=3,
        adults=1,
        checkin_date=None,
        currency="INR",
        limit=3
    ):
        """Return up to `limit` hotels as
        {hotel_name, location, price_per_night, rating}.
        """
        if not self.configured:
            return []

        city_code = self.resolve_location_code(destination, sub_type="CITY")
        if not city_code:
            return []

        # 1) hotels in the city -> hotelIds
        try:
            listing = self._get(
                "/v1/reference-data/locations/hotels/by-city",
                {"cityCode": city_code}
            )
        except Exception:
            return []

        hotel_ids = [
            h.get("hotelId")
            for h in (listing or {}).get("data", [])
            if h.get("hotelId")
        ][:20]

        if not hotel_ids:
            return []

        nights = max(1, int(nights or 1))
        if not checkin_date:
            checkin = datetime.now() + timedelta(days=30)
        else:
            checkin = datetime.strptime(checkin_date, "%Y-%m-%d")
        checkout = checkin + timedelta(days=nights)

        # 2) live offers for those hotels
        try:
            offers = self._get(
                "/v3/shopping/hotel-offers",
                {
                    "hotelIds": ",".join(hotel_ids),
                    "adults": max(1, int(adults or 1)),
                    "checkInDate": checkin.strftime("%Y-%m-%d"),
                    "checkOutDate": checkout.strftime("%Y-%m-%d"),
                    "currency": currency,
                    "bestRateOnly": "true"
                }
            )
        except Exception:
            return []

        return _normalize_hotels(offers, destination, nights, limit)


# ── pure normalisers (unit-testable, no network) ──────────────────────────

# The Amadeus TEST environment often ignores the requested currency and returns
# EUR (or the property's local currency). Approximate FX so prices are shown in
# INR instead of e.g. a 90-EUR hotel appearing as "Rs 90". Rates are static and
# intentionally rough; adjust as needed.
_FX_TO_INR = {
    "INR": 1.0, "EUR": 90.0, "USD": 83.0, "GBP": 105.0, "AED": 23.0,
    "SGD": 62.0, "JPY": 0.55, "THB": 2.4, "AUD": 55.0, "CAD": 61.0,
    "CHF": 94.0, "CNY": 11.5, "HKD": 10.6, "MYR": 18.0, "IDR": 0.0053,
}


def _to_inr(value, currency):
    """Convert an amount in `currency` to an integer INR price."""
    rate = _FX_TO_INR.get((currency or "INR").upper(), 1.0)
    try:
        amount = float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return 0
    return int(round(amount * rate))


def _normalize_flights(data, destination, limit):
    data = data or {}
    carriers = (data.get("dictionaries") or {}).get("carriers", {})
    results = []
    for offer in data.get("data", [])[:limit]:
        try:
            itinerary = offer["itineraries"][0]
            segments = itinerary["segments"]
            first, last = segments[0], segments[-1]
            carrier_code = first.get("carrierCode", "")
            price = offer.get("price", {})
            results.append({
                "destination": destination,
                "airline": carriers.get(carrier_code, carrier_code or "Unknown"),
                "departure": first.get("departure", {}).get("at", "N/A"),
                "arrival": last.get("arrival", {}).get("at", "N/A"),
                "estimated_price": _to_inr(
                    price.get("grandTotal") or price.get("total"),
                    price.get("currency")
                )
            })
        except (KeyError, IndexError, TypeError):
            continue
    return results


def _normalize_hotels(data, destination, nights, limit):
    data = data or {}
    results = []
    for entry in data.get("data", [])[:limit]:
        try:
            hotel = entry.get("hotel", {})
            offer = (entry.get("offers") or [{}])[0]
            price = offer.get("price", {})
            total_inr = _to_inr(price.get("total"), price.get("currency"))
            per_night = total_inr // max(1, nights) if total_inr else 0
            results.append({
                "hotel_name": hotel.get("name", "Unknown"),
                "location": hotel.get("cityCode", destination),
                "price_per_night": per_night,
                "rating": float(hotel.get("rating") or 0.0)
            })
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return results


# Module-level singleton reused by the flight/hotel tools.
amadeus_client = AmadeusClient()
