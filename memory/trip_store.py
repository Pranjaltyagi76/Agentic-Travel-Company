"""Persistent store for saved/shareable trips (SQLite).

The app's "User ID" acts as a lightweight account: trips are saved under that
id and listed back for it. Each saved trip gets a short share_id that anyone
can use to load the plan (get_trip), so trips are shareable without auth.
"""

import json
import sqlite3
import threading
import uuid
from datetime import datetime


class TripStore:

    def __init__(self, path="trips.sqlite"):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS saved_trips ("
            "trip_id TEXT PRIMARY KEY, user_id TEXT, destination TEXT, "
            "created_at TEXT, plan_json TEXT)"
        )
        self._conn.commit()

    def save_trip(self, user_id, plan):
        """Persist a plan under user_id; return its share id."""
        trip_id = uuid.uuid4().hex[:12]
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

    def delete_trip(self, trip_id):
        with self._lock:
            self._conn.execute(
                "DELETE FROM saved_trips WHERE trip_id=?", (trip_id,)
            )
            self._conn.commit()


# Module-level singleton used by the frontend.
trip_store = TripStore()
