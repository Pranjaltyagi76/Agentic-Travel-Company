"""TTL cache + tool-manager caching."""

import tools.tool_manager as tmmod
from tools.tool_manager import ToolManager
from tools.cache import TTLCache, make_key
from tools.tool_response import ToolResponse


# ── TTLCache ──────────────────────────────────────────────────────────────
def test_get_set_roundtrip():
    c = TTLCache(":memory:")
    assert c.get("k") is None
    c.set("k", {"a": 1})
    assert c.get("k") == {"a": 1}


def test_expired_entry_returns_none():
    c = TTLCache(":memory:")
    c.set("k", "v", ttl=-1)          # already in the past
    assert c.get("k") is None


def test_ttl_zero_means_no_expiry():
    c = TTLCache(":memory:")
    c.set("k", "v", ttl=0)
    assert c.get("k") == "v"


def test_make_key_is_order_independent_and_namespaced():
    assert make_key("f", {"a": 1, "b": 2}) == make_key("f", {"b": 2, "a": 1})
    assert make_key("f", {"a": 1}) != make_key("g", {"a": 1})


# ── ToolManager caching ───────────────────────────────────────────────────
def _isolate_cache(monkeypatch, ttl=3600):
    monkeypatch.setattr(tmmod, "cache", TTLCache(":memory:"))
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
