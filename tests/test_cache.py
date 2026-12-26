"""TTL cache + tool-manager caching."""

import json
import time

import tools.cache as cache_mod
import tools.tool_manager as tmmod
from tools.tool_manager import ToolManager
from config.database import SQLiteDatabase
from tools.cache import TTLCache, make_key
from tools.tool_response import ToolResponse


# ── TTLCache ──────────────────────────────────────────────────────────────
def test_get_set_roundtrip(db):
    c = TTLCache(db)
    assert c.get("k") is None
    c.set("k", {"a": 1})
    assert c.get("k") == {"a": 1}


def test_expired_entry_returns_none(db, monkeypatch):
    c = TTLCache(db)
    c.set("k", "v", ttl=60)
    assert c.get("k") == "v"

    # Jump past the expiry rather than sleeping. Capture the real clock
    # first — cache_mod.time IS the time module, so the lambda would recurse.
    _now = time.time()
    monkeypatch.setattr(cache_mod.time, "time", lambda: _now + 3600)
    assert c.get("k") is None


def test_non_positive_ttl_disables_caching(db):
    """CACHE_TTL_SECONDS=0 must mean 'off', not 'cache forever'."""
    c = TTLCache(db)
    c.set("k", "v", ttl=0)
    assert c.get("k") is None

    c.set("k", "v", ttl=-1)
    assert c.get("k") is None


def test_disabled_cache_never_serves(db):
    c = TTLCache(db, default_ttl=0)
    assert c.enabled is False
    c.set("k", "v")
    assert c.get("k") is None


def test_legacy_never_expiring_rows_are_treated_as_stale(db):
    """Rows written by the old zero-TTL path stored expires=0.0 forever."""
    c = TTLCache(db)
    db.execute(
        "INSERT INTO cache (key, value, expires) VALUES (?, ?, ?)",
        ("legacy", json.dumps("v"), 0.0),
    )
    assert c.get("legacy") is None


def test_purge_expired_removes_dead_rows(db, monkeypatch):
    c = TTLCache(db)
    c.set("live", "v", ttl=3600)
    c.set("dead", "v", ttl=60)

    _now = time.time()
    monkeypatch.setattr(cache_mod.time, "time", lambda: _now + 300)
    assert c.purge_expired() == 1

    remaining = db.query("SELECT key FROM cache")
    assert [r[0] for r in remaining] == ["live"]


def test_overwriting_a_key_replaces_value_and_expiry(db, monkeypatch):
    c = TTLCache(db)
    c.set("k", "old", ttl=60)
    c.set("k", "new", ttl=3600)
    _now = time.time()
    monkeypatch.setattr(cache_mod.time, "time", lambda: _now + 300)
    assert c.get("k") == "new"


def test_expiry_is_precise_to_the_second(db, monkeypatch):
    """A single-precision column would round a Unix time by up to a minute."""
    c = TTLCache(db)
    _now = time.time()
    monkeypatch.setattr(cache_mod.time, "time", lambda: _now)
    c.set("k", "v", ttl=10)
    monkeypatch.setattr(cache_mod.time, "time", lambda: _now + 9)
    assert c.get("k") == "v"
    monkeypatch.setattr(cache_mod.time, "time", lambda: _now + 11)
    assert c.get("k") is None


def test_storage_failure_is_a_cache_miss(db, monkeypatch):
    c = TTLCache(db)

    def down(*a, **k):
        raise RuntimeError("database unreachable")

    monkeypatch.setattr(db, "query", down)
    monkeypatch.setattr(db, "execute", down)
    c.set("k", "v")
    assert c.get("k") is None


def test_make_key_is_order_independent_and_namespaced():
    assert make_key("f", {"a": 1, "b": 2}) == make_key("f", {"b": 2, "a": 1})
    assert make_key("f", {"a": 1}) != make_key("g", {"a": 1})


# ── ToolManager caching ───────────────────────────────────────────────────
def _isolate_cache(monkeypatch, ttl=3600):
    monkeypatch.setattr(tmmod, "cache", TTLCache(SQLiteDatabase(":memory:")))
    monkeypatch.setattr(tmmod, "cache_ttl_seconds", lambda: ttl)


def test_success_is_cached_by_params(monkeypatch):
    _isolate_cache(monkeypatch)
    calls = {"n": 0}

    class CountTool:
        def run(self, **k):
            calls["n"] += 1
            return ToolResponse(success=True, tool_name="X", source="s",
                                data={"v": calls["n"]})

    tm = ToolManager()
    tm.register("x", CountTool())

    r1 = tm.execute("x", destination="Goa")
    r2 = tm.execute("x", destination="Goa")
    assert calls["n"] == 1              # 2nd call served from cache
    assert r1.data == r2.data

    tm.execute("x", destination="Bali")  # different params -> recompute
    assert calls["n"] == 2


def test_failures_are_not_cached(monkeypatch):
    _isolate_cache(monkeypatch)
    calls = {"n": 0}

    class FailTool:
        def run(self, **k):
            calls["n"] += 1
            return ToolResponse(success=False, tool_name="X", source="s",
                                data=None)

    tm = ToolManager()
    tm.register("x", FailTool())
    tm.execute("x")
    tm.execute("x")
    assert calls["n"] == 2              # never cached


def test_ttl_zero_disables_cache(monkeypatch):
    _isolate_cache(monkeypatch, ttl=0)
    calls = {"n": 0}

    class CountTool:
        def run(self, **k):
            calls["n"] += 1
            return ToolResponse(success=True, tool_name="X", source="s", data={})

    tm = ToolManager()
    tm.register("x", CountTool())
    tm.execute("x")
    tm.execute("x")
    assert calls["n"] == 2              # caching disabled


def test_only_inputs_that_change_the_result_are_in_the_key(monkeypatch):
    _isolate_cache(monkeypatch)
    calls = []

    class PickyTool:
        def cache_params(self, requirements=None, **k):
            return {"destination": requirements["destination"]}

        def run(self, **k):
            calls.append(k)
            return ToolResponse(success=True, tool_name="X", source="s", data={})

    tm = ToolManager()
    tm.register("x", PickyTool())
    tm.execute("x", requirements={"destination": "Goa", "budget": 1})
    tm.execute("x", requirements={"destination": "Goa", "budget": 2})
    assert len(calls) == 1
    tm.execute("x", requirements={"destination": "Bali", "budget": 2})
    assert len(calls) == 2


def test_real_tools_key_on_what_they_use():
    def key(name, **req):
        return tmmod.tool_manager.tools[name].cache_params(requirements=req)

    # Case and unrelated fields don't matter...
    assert key("visa", destination="Goa", budget=1) == key("visa", destination=" goa ")
    # ...but everything that shapes the answer does.
    assert key("flight", destination="Goa", origin="Mumbai") != key("flight", destination="Goa")
    assert key("hotel", destination="Goa", hotel_preference="luxury") != key("hotel", destination="Goa")
    assert key("itinerary", destination="Goa", days=3) != key("itinerary", destination="Goa", days=4)


def test_tool_ttl_applies_unless_configured_explicitly(monkeypatch):
    _isolate_cache(monkeypatch, ttl=60)
    ttls = []
    monkeypatch.setattr(tmmod.cache, "set", lambda k, v, ttl: ttls.append(ttl))

    class SlowChangingTool:
        cache_ttl = 999

        def run(self, **k):
            return ToolResponse(success=True, tool_name="X", source="s", data={})

    tm = ToolManager()
    tm.register("x", SlowChangingTool())

    monkeypatch.delenv("CACHE_TTL_SECONDS", raising=False)
    tm.execute("x")
    monkeypatch.setenv("CACHE_TTL_SECONDS", "60")
    tm.execute("x")
    assert ttls == [999, 60]
