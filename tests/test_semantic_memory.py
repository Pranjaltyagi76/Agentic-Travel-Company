"""TF-IDF semantic retrieval + memory_agent integration."""

import agents.memory_agent as ma
from memory.semantic_memory import retrieve_similar


_TRIPS = [
    {"destination": "Goa", "comments": "loved the beaches and cheap seafood",
     "budget": 40000, "approved": False},
    {"destination": "Manali", "comments": "snow trekking in the mountains",
     "budget": 60000, "approved": True},
    {"destination": "Paris", "comments": "museums art and culture",
     "budget": 200000, "approved": True},
]


def test_ranks_relevant_trip_first():
    top = retrieve_similar("a beach trip with seafood", _TRIPS, top_k=1)
    assert top and top[0]["destination"] == "Goa"

    top = retrieve_similar("mountain snow trekking", _TRIPS, top_k=1)
    assert top and top[0]["destination"] == "Manali"


def test_empty_and_top_k():
    assert retrieve_similar("anything", []) == []
    assert len(retrieve_similar("art museums culture beaches", _TRIPS, top_k=2)) <= 2


def test_irrelevant_query_returns_nothing():
    # no shared vocabulary -> score 0 -> filtered out
    assert retrieve_similar("zzzzz qqqqq", _TRIPS) == []


def test_memory_agent_uses_semantic_retrieval(monkeypatch):
    monkeypatch.setattr(ma, "load_memory", lambda user_id="": _TRIPS)
    monkeypatch.setattr(
        ma, "get_destination_history",
        lambda d, user_id="": [t for t in _TRIPS if t["destination"] == d],
    )
    out = ma.memory_agent({"user_query": "cheap beach holiday with seafood"})
    assert "Goa" in out["memory_summary"]
    # Goa was not approved -> planner should treat this as budget-sensitive
    assert out["budget_sensitive"] is True
