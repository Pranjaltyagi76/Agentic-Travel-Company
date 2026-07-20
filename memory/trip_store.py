"""Persistent store for saved/shareable trips (SQLite).

There is no authentication. Access is capability-based instead: both the
account id and the share id are full random uuid4 hex, so neither can be
guessed or enumerated by someone who wasn't given it. Anyone holding a share
id can load that one plan (get_trip); only the holder of the account id can
list or delete the trips saved under it.

Because the ids ARE the credential, treat them like one: never log them, and
never render someone else's.
"""

import json
import sqlite3
import threading
import uuid
from datetime import datetime

from config.paths import TRIPS_DB


class TripStore:

    def __init__(self, path=None):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(
            TRIPS_DB if path is None else path,
            check_same_thread=False,
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS saved_trips ("
            "trip_id TEXT PRIMARY KEY, user_id TEXT, destination TEXT, "
            "created_at TEXT, plan_json TEXT)"
        )
        self._conn.commit()

    def save_trip(self, user_id, plan):
        """Persist a plan under user_id; return its share id.

        The share id is the only thing protecting the plan, so it uses the
        full uuid4 hex — a truncated one is short enough to brute-force.
        """
        trip_id = uuid.uuid4().hex
        destination = (
            (plan or {}).get("extracted_requirements", {}) or {}
        ).get("destination", "Trip")
        created = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                "INSERT INTO saved_trips VALUES (?, ?, ?, ?, ?)",
                (trip_id, user_id or "guest", destination, created,
                 json.dumps(plan or {}, default=str)),
            )
            self._conn.commit()
        return trip_id

    def list_trips(self, user_id):
        """Trips saved by a user, newest first (metadata only)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT trip_id, destination, created_at FROM saved_trips "
                "WHERE user_id=? ORDER BY created_at DESC",
                (user_id or "guest",),
            ).fetchall()
        return [
            {"trip_id": r[0], "destination": r[1], "created_at": r[2]}
            for r in rows
        ]

    def get_trip(self, trip_id):
        """Load a saved plan by share id (works for any user)."""
        with self._lock:
            row = self._conn.execute(
                "SELECT plan_json FROM saved_trips WHERE trip_id=?", (trip_id,)
            ).fetchone()
        if not row:
            return None
        try:
            return json.loads(row[0])
        except (ValueError, TypeError):
            return None

    def delete_trip(self, trip_id, user_id):
        """Delete a trip, but only if it belongs to user_id.

        Scoped by owner so that holding a share id lets you read a plan
        without also letting you destroy it.
        """
        with self._lock:
            cursor = self._conn.execute(
                "DELETE FROM saved_trips WHERE trip_id=? AND user_id=?",
                (trip_id, user_id or "guest"),
            )
            self._conn.commit()
        return cursor.rowcount > 0


# Module-level singleton used by the frontend.
trip_store = TripStore()
