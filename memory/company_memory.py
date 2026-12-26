"""Log of past trips, used by the memory agent for recall.

Recall is a nice-to-have: if storage fails, the agent plans without it, so
nothing here raises. Each trip is its own row, so concurrent writers can't
overwrite each other.
"""

import json
import time
import uuid

from config.database import open_database
from config.logging_config import get_logger
from config.paths import COMPANY_MEMORY_DB

logger = get_logger(__name__)

# The memory agent loads and ranks these on every run, so this caps read cost.
MAX_ENTRIES = 500


class CompanyMemory:

    def __init__(self, db):
        self._db = db
        db.setup(lambda conn: conn.execute(
            "CREATE TABLE IF NOT EXISTS company_memory ("
            "id TEXT PRIMARY KEY, created_at DOUBLE PRECISION, "
            "destination TEXT, entry_json TEXT)"
        ))

    def add(self, destination, budget, approved, comments):
        entry = {
            "destination": destination,
            "budget": budget,
            "approved": approved,
            "comments": comments,
        }
        try:
            self._db.execute(
                "INSERT INTO company_memory "
                "(id, created_at, destination, entry_json) VALUES (?, ?, ?, ?)",
                (uuid.uuid4().hex, time.time(), destination,
                 json.dumps(entry, default=str)),
            )
        except Exception as exc:
            logger.warning("Could not save trip memory: %s", exc)

    def load(self, destination=None):
        """The most recent MAX_ENTRIES trips, oldest first."""
        where, params = "", ()
        if destination is not None:
            where, params = "WHERE destination = ? ", (destination,)
        try:
            rows = self._db.query(
                f"SELECT entry_json FROM company_memory {where}"
                "ORDER BY created_at DESC LIMIT ?",
                (*params, MAX_ENTRIES),
            )
            return [json.loads(row[0]) for row in reversed(rows)]
        except Exception as exc:
            logger.warning("Trip memory unavailable, planning without: %s", exc)
            return []


_memory = CompanyMemory(open_database(COMPANY_MEMORY_DB))


def load_memory():
    """Every remembered trip, oldest first."""
    return _memory.load()


def add_trip_memory(destination, budget, approved, comments):
    _memory.add(destination, budget, approved, comments)


def get_destination_history(destination):
    """Past trips to one destination."""
    return _memory.load(destination) if destination else []
