"""Log of past trips, used by the memory agent for recall.

Recall is a nice-to-have: if storage fails, the agent plans without it, so
nothing here raises. Each trip is its own row, so concurrent writers can't
overwrite each other.
"""

import json
import time
import uuid

from config.database import add_column, open_database
from config.logging_config import get_logger
from config.paths import COMPANY_MEMORY_DB

logger = get_logger(__name__)

# The memory agent loads and ranks these on every run, so this caps read cost.
MAX_ENTRIES = 500


class CompanyMemory:

    def __init__(self, db):
        self._db = db
        def create(conn):
            conn.execute(
                "CREATE TABLE IF NOT EXISTS company_memory ("
                "id TEXT PRIMARY KEY, created_at DOUBLE PRECISION, "
                "destination TEXT, entry_json TEXT)")
            # Whose trip it was: recall only ever uses a person's own trips.
            # Trips from before accounts, and from scripts, have "".
            add_column(conn, "company_memory", "user_id", "TEXT DEFAULT ''")
        db.setup(create)

    def add(self, destination, budget, approved, comments, user_id=""):
        entry = {
            "destination": destination,
            "budget": budget,
            "approved": approved,
            "comments": comments,
        }
        try:
            self._db.execute(
                "INSERT INTO company_memory "
                "(id, created_at, destination, entry_json, user_id) "
                "VALUES (?, ?, ?, ?, ?)",
                (uuid.uuid4().hex, time.time(), destination,
                 json.dumps(entry, default=str), user_id or ""),
            )
        except Exception as exc:
            logger.warning("Could not save trip memory: %s", exc)

    def load(self, destination=None, user_id=""):
        """A person's most recent MAX_ENTRIES trips, oldest first."""
        where, params = "WHERE user_id = ? ", (user_id or "",)
        if destination is not None:
            where, params = where + "AND destination = ? ", (*params, destination)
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

    def forget(self, user_id):
        self._db.execute(
            "DELETE FROM company_memory WHERE user_id = ?", (user_id,))


_memory = CompanyMemory(open_database(COMPANY_MEMORY_DB))


def load_memory(user_id=""):
    """A person's remembered trips, oldest first."""
    return _memory.load(user_id=user_id)


def add_trip_memory(destination, budget, approved, comments, user_id=""):
    _memory.add(destination, budget, approved, comments, user_id)


def get_destination_history(destination, user_id=""):
    """A person's past trips to one destination."""
    return _memory.load(destination, user_id) if destination else []


def forget_user(user_id):
    _memory.forget(user_id)
