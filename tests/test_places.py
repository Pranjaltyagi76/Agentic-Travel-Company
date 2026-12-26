"""Places on the map: found, cached, sanity-checked and time-limited."""

from backend.places import locate_plan
from config.database import SQLiteDatabase
from tools.cache import TTLCache

UDAIPUR = (24.58, 73.71, 24.50, 24.66, 73.62, 73.80)
PLACES = {
    "udaipur": UDAIPUR,
    "city palace, udaipur": (24.576, 73.683, 0, 0, 0, 0),
    "lake pichola, udaipur": (24.572, 73.679, 0, 0, 0, 0),
    "fateh sagar lake, udaipur": (24.600, 73.676, 0, 0, 0, 0),
    # The same name in another country: not the place the plan means.
    "jag mandir, udaipur": (51.5, -0.12, 0, 0, 0, 0),
}
PLAN = {
    "extracted_requirements": {"destination": "Udaipur"},
    "itinerary": [
        {"day": 1, "places": ["City Palace", "Lake Pichola", "city palace",
                              "Jag Mandir"]},
        {"day": 2, "places": ["Fateh Sagar Lake", "Nowhere Cafe"]},
    ],
}


class Geocoder:
    def __init__(self):
        self.asked = []

    def __call__(self, query):
        self.asked.append(query)
        return PLACES.get(query.lower())


def cache():
    return TTLCache(SQLiteDatabase(":memory:"))


def test_places_are_found_per_day():
    result = locate_plan(PLAN, Geocoder(), cache())
    assert result["center"] == {"name": "Udaipur", "lat": 24.58, "lon": 73.71}
    assert [[p["name"] for p in d["places"]] for d in result["days"]] == [
        ["City Palace", "Lake Pichola"], ["Fateh Sagar Lake"]]
    assert result["missing"] == ["Jag Mandir", "Nowhere Cafe"]
    assert result["complete"] is True


def test_answers_are_cached_including_misses():
    store, first, second = cache(), Geocoder(), Geocoder()
    locate_plan(PLAN, first, store)
    assert len(first.asked) == 6                 # duplicate asked once
    assert locate_plan(PLAN, second, store) == locate_plan(PLAN, first, store)
    assert second.asked == []


def test_a_slow_lookup_continues_next_time():
    store = cache()
    partial = locate_plan(PLAN, Geocoder(), store, seconds=0)
    assert partial == {"center": None, "days": [], "missing": [],
                       "complete": False}
    assert locate_plan(PLAN, Geocoder(), store)["complete"] is True


def test_a_failed_lookup_is_not_remembered():
    def down(query):
        raise TimeoutError

    store = cache()
    assert locate_plan(PLAN, down, store)["complete"] is False
    assert locate_plan(PLAN, Geocoder(), store)["center"] is not None


def test_nothing_to_map():
    assert locate_plan({}, Geocoder(), cache())["center"] is None
    unknown = {"extracted_requirements": {"destination": "Atlantis"}}
    assert locate_plan(unknown, Geocoder(), cache())["complete"] is True
