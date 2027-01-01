"""Finding places on the map with OpenStreetMap's Nominatim.

Its usage policy allows one request a second, so every answer is cached for
30 days and a lookup waits its turn.
"""

import threading
import time

from config.logging_config import get_logger
from tools.base_tool import normalize
from tools.cache import cache as default_cache, make_key

logger = get_logger(__name__)

FOUND_TTL = 30 * 24 * 3600
NOT_FOUND_TTL = 7 * 24 * 3600
_MIN_GAP_SECONDS = 1.1

_lock = threading.Lock()
_last_request = 0.0


def nominatim(query):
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


class Lookup:
    """Cached lookups that stop asking after `seconds`."""

    def __init__(self, geocode=None, cache=None, seconds=10):
        self._geocode = geocode or nominatim
        self._cache = cache or default_cache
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


def find_place(query):
    """Look up one place; returns (lat, lon, south, north, west, east) or None."""
    return Lookup()(query)
