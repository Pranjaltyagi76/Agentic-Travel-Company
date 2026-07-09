"""Saved / shareable trip store."""

from memory.trip_store import TripStore


_PLAN = {
    "extracted_requirements": {"destination": "Goa", "budget": 40000},
    "flight_options": [{"airline": "IndiGo", "estimated_price": 6500}],
}


def test_save_list_get_roundtrip():
    store = TripStore(":memory:")
    tid = store.save_trip("aarohi", _PLAN)
    assert isinstance(tid, str) and len(tid) == 12

    trips = store.list_trips("aarohi")
    assert len(trips) == 1
    assert trips[0]["destination"] == "Goa"
    assert trips[0]["trip_id"] == tid

    loaded = store.get_trip(tid)
    assert loaded["extracted_requirements"]["destination"] == "Goa"
    assert loaded["flight_options"][0]["airline"] == "IndiGo"


def test_trips_are_scoped_per_user():
    store = TripStore(":memory:")
    store.save_trip("alice", _PLAN)
    store.save_trip("bob", _PLAN)
    assert len(store.list_trips("alice")) == 1
    assert len(store.list_trips("bob")) == 1
    assert store.list_trips("carol") == []


def test_share_id_works_across_users():
    store = TripStore(":memory:")
    tid = store.save_trip("alice", _PLAN)
    # bob can load alice's trip by share id
    assert store.get_trip(tid)["extracted_requirements"]["destination"] == "Goa"
    assert store.get_trip("nonexistent") is None


def test_delete():
    store = TripStore(":memory:")
    tid = store.save_trip("alice", _PLAN)
    store.delete_trip(tid)
    assert store.get_trip(tid) is None
    assert store.list_trips("alice") == []
