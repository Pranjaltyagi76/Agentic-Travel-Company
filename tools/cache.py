"""Small TTL cache (SQLite-backed) for tool results.

Repeated identical tool calls — e.g. the same destination searched again, or a
revision that doesn't change flight parameters — are served from cache instead
of re-hitting Amadeus/Tavily/the LLM. Only successful results are cached.

Disable or tune via CACHE_TTL_SECONDS (0 disables caching).
"""

import hashlib
import json
import os
import sqlite3
import threading
import time


def cache_ttl_seconds():
    try:
        return int(os.getenv("CACHE_TTL_SECONDS", "3600"))
    except ValueError:
        return 3600


def make_key(namespace, params):
    """Stable hash for a namespace + params dict (order-independent)."""
    raw = namespace + "|" + json.dumps(params, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class TTLCache:

    def __init__(self, path="cache.sqlite", default_ttl=3600):
        self.default_ttl = default_ttl
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS cache "
            "(key TEXT PRIMARY KEY, value TEXT, expires REAL)"
        )
        self._conn.commit()

    def get(self, key):
        with self._lock:
            row = self._conn.execute(
                "SELECT value, expires FROM cache WHERE key=?", (key,)
            ).fetchone()
        if not row:
            return None
        value, expires = row
        if expires and time.time() > expires:
            self.delete(key)
            return None
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return None

    def set(self, key, value, ttl=None):
        ttl = self.default_ttl if ttl is None else ttl
        expires = time.time() + ttl if ttl else 0.0
        try:
            payload = json.dumps(value)
        except (TypeError, ValueError):
            return  # non-serialisable -> skip caching
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO cache (key, value, expires) "
                "VALUES (?, ?, ?)",
                (key, payload, expires),
            )
            self._conn.commit()

    def delete(self, key):
        with self._lock:
            self._conn.execute("DELETE FROM cache WHERE key=?", (key,))
            self._conn.commit()

    def clear(self):
        with self._lock:
            self._conn.execute("DELETE FROM cache")
            self._conn.commit()


# Module-level singleton used by the tool manager.
cache = TTLCache(default_ttl=cache_ttl_seconds())
