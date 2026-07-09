"""Interactive itinerary map (folium + geopy).

Renders the destination and each day's named places on a map, colours markers
by day, and draws a route line per day. Designed to degrade gracefully:

- Geocoding failures / offline mode -> those markers are skipped.
- If even the destination can't be geocoded, build_itinerary_map returns None
  and the caller should show a friendly fallback instead of a map.

The geocoder is injectable (see `geocode_fn`) so the module is unit-testable
without any network access.
"""

from functools import lru_cache

from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter

import folium


# Distinct colours cycled per itinerary day.
_DAY_COLORS = [
    "red", "blue", "green", "purple", "orange",
    "darkred", "cadetblue", "darkgreen", "darkpurple", "pink"
]

# Fallback city coordinates so the destination marker still shows if the
# online geocoder is unreachable or rate-limited.
_FALLBACK_COORDS = {
    "paris": (48.8566, 2.3522), "london": (51.5074, -0.1278),
    "new york": (40.7128, -74.0060), "dubai": (25.2048, 55.2708),
    "singapore": (1.3521, 103.8198), "tokyo": (35.6762, 139.6503),
    "bangkok": (13.7563, 100.5018), "bali": (-8.3405, 115.0920),
    "rome": (41.9028, 12.4964), "barcelona": (41.3874, 2.1686),
    "amsterdam": (52.3676, 4.9041), "goa": (15.2993, 74.1240),
    "delhi": (28.6139, 77.2090), "new delhi": (28.6139, 77.2090),
    "mumbai": (19.0760, 72.8777), "bangalore": (12.9716, 77.5946),
    "jaipur": (26.9124, 75.7873), "kerala": (10.8505, 76.2711),
    "manali": (32.2432, 77.1892), "shimla": (31.1048, 77.1734),
    "istanbul": (41.0082, 28.9784), "sydney": (-33.8688, 151.2093),
    "kuala lumpur": (3.1390, 101.6869), "hong kong": (22.3193, 114.1694),
}

# Fields in a day dict that may name a place worth mapping, in visit order.
_ACTIVITY_FIELDS = [
    "morning_activity",
    "afternoon_activity",
    "breakfast",
    "lunch",
    "dinner"
]


def _default_geocoder():
    """A rate-limited Nominatim geocoder (1 req/sec, OSM usage policy)."""

    locator = Nominatim(
        user_agent="ai_travel_company_map"
    )

    return RateLimiter(
        locator.geocode,
        min_delay_seconds=1.0,
        error_wait_seconds=2.0,
        max_retries=1,
        swallow_exceptions=True
    )


@lru_cache(maxsize=256)
def _geocode_cached(query, geocode_fn):
    """Cache lookups so repeated place names aren't re-queried."""

    try:
        location = geocode_fn(query)
    except Exception:
        return None

    if location is None:
        return None

    return (location.latitude, location.longitude)


def _day_places(day):
    """Extract mappable place names from one itinerary day, in order.

    Prefers an explicit `places` list; otherwise falls back to the activity
    fields (which may be free text, so those get destination-qualified by the
    caller before geocoding).
    """

    places = day.get("places")

    if isinstance(places, list) and places:
        return [str(p) for p in places if p]

    found = []

    for field in _ACTIVITY_FIELDS:

        value = day.get(field)

        if value and isinstance(value, str):
            found.append(value)

    return found


def build_itinerary_map(
    destination,
    itinerary,
    geocode_fn=None
):
    """Build a folium.Map for the destination + itinerary, or None.

    Args:
        destination: destination string (map centre).
        itinerary:   list of day dicts.
        geocode_fn:  callable(query)->location or None. Injected for testing;
                     defaults to a rate-limited Nominatim geocoder.
    """

    if geocode_fn is None:
        geocode_fn = _default_geocoder()

    if not destination:
        return None

    center = _geocode_cached(destination, geocode_fn)

    if center is None:
        # Geocoder unreachable/rate-limited: fall back to a known city centre.
        center = _FALLBACK_COORDS.get(destination.strip().lower())

    if center is None:
        # Can't even place the destination -> no meaningful map.
        return None

    fmap = folium.Map(
        location=list(center),
        zoom_start=11,
        tiles="OpenStreetMap"
    )

    # Destination marker (home base).
    folium.Marker(
        location=list(center),
        popup=f"📍 {destination}",
        tooltip=destination,
        icon=folium.Icon(color="black", icon="home", prefix="fa")
    ).add_to(fmap)

    for index, day in enumerate(itinerary or []):

        day_number = day.get("day", index + 1)
        color = _DAY_COLORS[index % len(_DAY_COLORS)]

        route_points = []

        for place in _day_places(day):

            # Qualify with destination so free-text/ambiguous names resolve
            # near the trip (e.g. "Baga Beach" -> "Baga Beach, Goa").
            query = (
                place
                if destination.lower() in place.lower()
                else f"{place}, {destination}"
            )

            coords = _geocode_cached(query, geocode_fn)

            if coords is None:
                continue

            route_points.append(list(coords))

            folium.Marker(
                location=list(coords),
                popup=f"Day {day_number}: {place}",
                tooltip=f"Day {day_number}",
                icon=folium.Icon(color=color, icon="flag", prefix="fa")
            ).add_to(fmap)

        # Draw the day's route if it has 2+ located stops.
        if len(route_points) >= 2:
            folium.PolyLine(
                locations=route_points,
                color=color,
                weight=3,
                opacity=0.7,
                tooltip=f"Day {day_number} route"
            ).add_to(fmap)

    return fmap
