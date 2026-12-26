"""Persistent store for saved/shareable trips.

There is no authentication. Access is capability-based instead: both the
account id and the share id are full random uuid4 hex, so neither can be
guessed or enumerated by someone who wasn't given it. Anyone holding a share
id can load that one plan (get_trip); only the holder of the account id can
list or delete the trips saved under it.

Because the ids ARE the credential, treat them like one: never log them, and
never render someone else's.
"""

import json
import uuid
from datetime import datetime

from config.database import add_column, open_database
from config.paths import TRIPS_DB


class TripStore:

    def __init__(self, db):
        self._db = db
        db.setup(lambda conn: conn.execute(
            "CREATE TABLE IF NOT EXISTS saved_trips ("
            "trip_id TEXT PRIMARY KEY, user_id TEXT, destination TEXT, "
            "created_at TEXT, plan_json TEXT)"
        ))
        db.setup(lambda conn: conn.execute(
            "CREATE INDEX IF NOT EXISTS saved_trips_by_user "
            "ON saved_trips (user_id, created_at)"
        ))
        # The plan a trip was saved from, so saving it twice keeps one copy.
        db.setup(lambda conn: add_column(
            conn, "saved_trips", "run_id", "TEXT DEFAULT ''"))

    def save_trip(self, user_id, plan, run_id=""):
        """Persist a plan under user_id; return its share id.

        The share id is the only thing protecting the plan, so it uses the
        full uuid4 hex — a truncated one is short enough to brute-force.
        """
        if run_id:
            existing = self.trip_for_run(user_id, run_id)
            if existing:
                return existing
        trip_id = uuid.uuid4().hex
        destination = (
            (plan or {}).get("extracted_requirements", {}) or {}
        ).get("destination", "Trip")
        created = datetime.now().isoformat(timespec="seconds")
        self._db.execute(
            "INSERT INTO saved_trips "
            "(trip_id, user_id, destination, created_at, plan_json, run_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (trip_id, user_id or "guest", destination, created,
             json.dumps(plan or {}, default=str), run_id or ""),
        )
        return trip_id

    def trip_for_run(self, user_id, run_id):
        """The trip a user saved from this plan, if any."""
        rows = self._db.query(
            "SELECT trip_id FROM saved_trips WHERE user_id = ? AND run_id = ?",
            (user_id, run_id))
        return rows[0][0] if rows else None

    def delete_all(self, user_id):
        self._db.execute(
            "DELETE FROM saved_trips WHERE user_id = ?", (user_id,))

    def list_trips(self, user_id):
        """Trips saved by a user, newest first (metadata only)."""
        rows = self._db.query(
            "SELECT trip_id, destination, created_at FROM saved_trips "
            "WHERE user_id = ? ORDER BY created_at DESC",
            (user_id or "guest",),
        )
        return [
            {"trip_id": r[0], "destination": r[1], "created_at": r[2]}
            for r in rows
        ]

    def get_trip(self, trip_id):
        """Load a saved plan by share id (works for any user)."""
        rows = self._db.query(
            "SELECT plan_json FROM saved_trips WHERE trip_id = ?", (trip_id,)
        )
        if not rows:
            return None
        try:
            return json.loads(rows[0][0])
        except (ValueError, TypeError):
            return None

    def delete_trip(self, trip_id, user_id):
        """Delete a trip, but only if it belongs to user_id.

        Scoped by owner so that holding a share id lets you read a plan
        without also letting you destroy it.
        """
        return self._db.execute(
            "DELETE FROM saved_trips WHERE trip_id = ? AND user_id = ?",
            (trip_id, user_id or "guest"),
        ) > 0


# Module-level singleton used by the frontend.
trip_store = TripStore(open_database(TRIPS_DB))
