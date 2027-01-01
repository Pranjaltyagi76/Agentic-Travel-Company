"""Where a plan's places are, for the map on the website.

Lookups are slow (see tools/geocoding.py), so one request spends at most
LOOKUP_SECONDS on new ones. The reply then says it isn't complete, and asking
again continues where it stopped.
"""

import math

from tools.geocoding import Lookup, nominatim

LOOKUP_SECONDS = 15
MIN_RADIUS_KM = 150


def _distance_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(h))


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

    lookup = Lookup(geocode or nominatim, cache, seconds)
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
