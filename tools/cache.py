"""Small TTL cache (SQLite-backed) for tool results.

Repeated identical tool calls — e.g. the same destination searched again, or a
revision that doesn't change flight parameters — are served from cache instead
of re-hitting Amadeus/Tavily/the LLM. Only successful results are cached.

Disable or tune via CACHE_TTL_SECONDS. A value <= 0 disables caching entirely:
nothing is stored and nothing is served. (It used to mean "never expire", which
was the exact opposite of what the docs promised.)
"""

import hashlib
import json
import os
import sqlite3
import threading
import time

from config.paths import CACHE_DB

_DEFAULT_TTL = 3600

# Purge expired rows at most this often, so a long-lived process doesn't
# accumulate dead entries that are only ever cleaned up on a chance read.
_PURGE_INTERVAL_SECONDS = 300


def cache_ttl_seconds():
    """Configured TTL in seconds. <= 0 means caching is off."""
    try:
        return int(os.getenv("CACHE_TTL_SECONDS", str(_DEFAULT_TTL)))
    except (TypeError, ValueError):
        return _DEFAULT_TTL


def make_key(namespace, params):
    """Stable hash for a namespace + params dict (order-independent)."""
    raw = namespace + "|" + json.dumps(params, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class TTLCache:

    def __init__(self, path=None, default_ttl=_DEFAULT_TTL):
        self.default_ttl = default_ttl
        self._lock = threading.Lock()
        self._last_purge = time.monotonic()
        self._conn = sqlite3.connect(
            CACHE_DB if path is None else path,
            check_same_thread=False,
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS cache "
            "(key TEXT PRIMARY KEY, value TEXT, expires REAL)"
        )
        self._conn.commit()

    @property
    def enabled(self):
        return self.default_ttl > 0

    def get(self, key):
        if not self.enabled:
            return None

        with self._lock:
            row = self._conn.execute(
                "SELECT value, expires FROM cache WHERE key=?", (key,)
            ).fetchone()
        if not row:
            return None
        value, expires = row

        # expires <= 0 only occurs in rows written by an older build, where a
        # zero TTL was stored as "never expires". Treat those as stale.
        if not expires or time.time() > expires:
            self.delete(key)
            return None

        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return None

    def set(self, key, value, ttl=None):
        ttl = self.default_ttl if ttl is None else ttl

        # A non-positive TTL means "don't cache", not "cache forever".
        if ttl <= 0:
            return

        expires = time.time() + ttl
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

        self._maybe_purge()

    def purge_expired(self):
        """Drop every dead row; returns how many were removed.

        Reads only evict the one key they touch, so a key that's written and
        never read again would otherwise sit in the file forever.
        """
        with self._lock:
            cursor = self._conn.execute(
                "DELETE FROM cache WHERE expires <= 0 OR expires < ?",
                (time.time(),),
            )
            self._conn.commit()
            self._last_purge = time.monotonic()
        return cursor.rowcount

    def _maybe_purge(self):
        """Purge on write, but at most once per _PURGE_INTERVAL_SECONDS."""
        if time.monotonic() - self._last_purge < _PURGE_INTERVAL_SECONDS:
            return
        self.purge_expired()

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
