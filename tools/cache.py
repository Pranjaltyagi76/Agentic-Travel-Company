"""Small TTL cache for tool results.

Repeated identical tool calls — e.g. the same destination searched again, or a
revision that doesn't change flight parameters — are served from cache instead
of re-hitting Tavily/the LLM. Only successful results are cached.

Disable or tune via CACHE_TTL_SECONDS. A value <= 0 disables caching entirely:
nothing is stored and nothing is served. (It used to mean "never expire", which
was the exact opposite of what the docs promised.)

The cache only saves work, so a storage failure counts as a miss.
"""

import hashlib
import json
import os
import time

from config.database import open_database
from config.logging_config import get_logger
from config.paths import CACHE_DB

logger = get_logger(__name__)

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

    def __init__(self, db, default_ttl=_DEFAULT_TTL):
        self.default_ttl = default_ttl
        self._last_purge = time.monotonic()
        self._db = db
        # DOUBLE PRECISION, not REAL: Postgres's REAL is too coarse to hold a
        # Unix timestamp and would shift expiry times by a minute or more.
        db.setup(lambda conn: conn.execute(
            "CREATE TABLE IF NOT EXISTS cache "
            "(key TEXT PRIMARY KEY, value TEXT, expires DOUBLE PRECISION)"
        ))

    @property
    def enabled(self):
        return self.default_ttl > 0

    def get(self, key):
        if not self.enabled:
            return None

        try:
            # Expiry <= 0 only occurs in rows written by an older build, where
            # a zero TTL meant "never expires". This treats them as stale.
            rows = self._db.query(
                "SELECT value FROM cache WHERE key = ? AND expires > ?",
                (key, time.time()),
            )
            return json.loads(rows[0][0]) if rows else None
        except Exception as exc:
            logger.warning("Cache read failed: %s", exc)
            return None

    def set(self, key, value, ttl=None):
        ttl = self.default_ttl if ttl is None else ttl

        # A non-positive TTL means "don't cache", not "cache forever".
        if ttl <= 0:
            return

        try:
            self._db.execute(
                "INSERT INTO cache (key, value, expires) VALUES (?, ?, ?) "
                "ON CONFLICT (key) DO UPDATE SET "
                "value = excluded.value, expires = excluded.expires",
                (key, json.dumps(value), time.time() + ttl),
            )
            self._maybe_purge()
        except Exception as exc:
            logger.warning("Cache write failed: %s", exc)

    def purge_expired(self):
        """Drop every dead row; returns how many were removed."""
        self._last_purge = time.monotonic()
        return self._db.execute(
            "DELETE FROM cache WHERE expires < ?", (time.time(),)
        )

    def _maybe_purge(self):
        """Purge on write, but at most once per _PURGE_INTERVAL_SECONDS."""
        if time.monotonic() - self._last_purge < _PURGE_INTERVAL_SECONDS:
            return
        self.purge_expired()


# Module-level singleton used by the tool manager.
cache = TTLCache(open_database(CACHE_DB), default_ttl=cache_ttl_seconds())
