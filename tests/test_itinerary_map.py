"""Interactive itinerary map (offline, injected geocoder)."""

from ui.itinerary_map import build_itinerary_map


class _Loc:
    def __init__(self, lat, lon):
        self.latitude = lat
        self.longitude = lon


_DB = {
    "goa": _Loc(15.2993, 74.1240),
    "baga beach, goa": _Loc(15.5553, 73.7517),
    "fort aguada, goa": _Loc(15.4926, 73.7736),
}


def _fake_geocode(query):
    return _DB.get(query.lower())


def test_markers_and_route_line():
    itinerary = [
        {"day": 1, "places": ["Baga Beach", "Fort Aguada"]},
        {"day": 2, "morning_activity": "Baga Beach", "dinner": "Unknown Cafe"},
    ]
    m = build_itinerary_map("Goa", itinerary, geocode_fn=_fake_geocode)
    assert m is not None
    html = m.get_root().render()
    # destination + 2 (day1) + 1 (day2 Baga; Unknown Cafe unlocatable) = 4
    assert html.count("L.marker(") == 4
    # day1 has 2 located stops -> one route polyline
    assert html.count("L.polyline(") == 1


def test_none_when_destination_unlocatable():
    assert build_itinerary_map("Atlantis", [{"day": 1, "places": ["x"]}],
                               geocode_fn=lambda q: None) is None


def test_none_for_empty_destination():
    assert build_itinerary_map("", [{"day": 1}], geocode_fn=_fake_geocode) is None


def test_fallback_coords_when_geocoder_fails():
    # Geocoder returns None, but a known city still maps via fallback coords.
    m = build_itinerary_map("Paris", [], geocode_fn=lambda q: None)
    assert m is not None
    assert m.get_root().render().count("L.marker(") == 1  # destination marker


def test_unknown_city_without_geocoder_returns_none():
    assert build_itinerary_map("Nowheresville", [], geocode_fn=lambda q: None) is None
