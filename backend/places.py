"""Where a plan's places are, for the map on the website.

Places are looked up with OpenStreetMap's Nominatim. Its usage policy allows
one request a second, so every answer is cached for 30 days, a lookup waits
its turn, and one request spends at most LOOKUP_SECONDS on new lookups. The
reply then says it isn't complete, and asking again continues where it
stopped.
"""

import math
import threading
import time

from config.logging_config import get_logger
from tools.base_tool import normalize
from tools.cache import cache as default_cache, make_key

logger = get_logger(__name__)

LOOKUP_SECONDS = 15
FOUND_TTL = 30 * 24 * 3600
NOT_FOUND_TTL = 7 * 24 * 3600
MIN_RADIUS_KM = 150
_MIN_GAP_SECONDS = 1.1

_lock = threading.Lock()
_last_request = 0.0


def _nominatim(query):
    """Find one place; returns (lat, lon, south, north, west, east) or None."""
    global _last_request
    from geopy.geocoders import Nominatim   # slow to import, rarely needed

    with _lock:
        wait = _last_request + _MIN_GAP_SECONDS - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            found = Nominatim(
                user_agent="ai-travel-company-map/1.0", timeout=5,
            ).geocode(query, language="en")
        finally:
            _last_request = time.monotonic()
    if found is None:
        return None
    south, north, west, east = (
        float(v) for v in found.raw.get("boundingbox") or [0, 0, 0, 0])
    return found.latitude, found.longitude, south, north, west, east


def _distance_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(h))


class _Lookup:
    def __init__(self, geocode, cache, seconds):
        self._geocode = geocode
        self._cache = cache
        self._deadline = time.monotonic() + seconds
        self.complete = True

    def __call__(self, query):
        key = make_key("place", {"q": normalize(query)})
        cached = self._cache.get(key)
        if cached is not None:
            return tuple(cached["at"]) if cached.get("at") else None
        if time.monotonic() >= self._deadline:
            self.complete = False
            return None
        try:
            found = self._geocode(query)
        except Exception as exc:
            # Not cached: the service may be down for a moment.
            logger.warning("Place lookup failed: %s", type(exc).__name__)
            self.complete = False
            return None
        self._cache.set(
            key, {"at": list(found) if found else None},
            FOUND_TTL if found else NOT_FOUND_TTL)
        return found


def _places(day):
    seen = []
    for place in day.get("places") or []:
        name = " ".join(str(place).split())
        if name and name.lower() not in (s.lower() for s in seen):
            seen.append(name)
    return seen


def locate_plan(plan, geocode=None, cache=None, seconds=LOOKUP_SECONDS):
    """The destination and each day's places, with coordinates.

    A place is left out if it can't be found or lies far from the
    destination, which usually means the name matched somewhere else.
    """
    plan = plan or {}
    destination = (
        (plan.get("extracted_requirements") or {}).get("destination") or ""
    ).strip()
    empty = {"center": None, "days": [], "missing": [], "complete": True}
    if not destination:
        return empty

    lookup = _Lookup(geocode or _nominatim, cache or default_cache, seconds)
    home = lookup(destination)
    if home is None:
        return {**empty, "complete": lookup.complete}

    lat, lon, south, north, west, east = home
    radius = max(MIN_RADIUS_KM, _distance_km((south, west), (north, east)))
    days, missing = [], []
    for index, day in enumerate(plan.get("itinerary") or []):
        if not isinstance(day, dict):
            continue
        located = []
        for name in _places(day):
            query = (name if destination.lower() in name.lower()
                     else f"{name}, {destination}")
            found = lookup(query)
            if found and _distance_km((lat, lon), found[:2]) <= radius:
                located.append({"name": name, "lat": found[0], "lon": found[1]})
            elif lookup.complete or found:
                missing.append(name)
        days.append({"day": day.get("day") or index + 1, "places": located})

    return {
        "center": {"name": destination, "lat": lat, "lon": lon},
        "days": days,
        "missing": missing,
        "complete": lookup.complete,
    }
