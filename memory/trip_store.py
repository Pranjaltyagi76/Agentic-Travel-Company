"""Persistent store for saved/shareable trips.

Trips are saved under the signed-in person's user id (see backend/accounts.py).
The trip id is full random uuid4 hex, so it can't be guessed: anyone holding
it can load that one plan (get_trip), and only its owner can list or delete
it. The trip id is what a share link carries, so never log it.
"""

import json
import uuid
from datetime import datetime

from config.database import add_column, open_database
from config.paths import TRIPS_DB
from memory.group_store import GroupStore
from memory.photo_store import PhotoStore
from memory.reminder_store import ReminderStore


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
        # What the owner booked and paid, kept apart from the plan because
        # only they may see it: the plan is what a share link shows.
        db.setup(lambda conn: conn.execute(
            "CREATE TABLE IF NOT EXISTS trip_bookings ("
            "trip_id TEXT, kind TEXT, name TEXT, paid BIGINT, "
            "PRIMARY KEY (trip_id, kind))"
        ))

        # Their packing list, private for the same reason.
        db.setup(lambda conn: conn.execute(
            "CREATE TABLE IF NOT EXISTS trip_packing ("
            "trip_id TEXT PRIMARY KEY, items_json TEXT)"
        ))
        # Whoever is going along. Deleting a trip deletes its group.
        self.groups = GroupStore(db)
        self.photos = PhotoStore(db)
        self.reminders = ReminderStore(db)

    def count(self):
        return self._db.query("SELECT COUNT(*) FROM saved_trips")[0][0]

    def can_join_in(self, trip_id, user_id):
        """Whether someone is going: the trip's owner or in its group."""
        return (self.owns(trip_id, user_id)
                or self.groups.member_id(trip_id, user_id) is not None)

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

    def owns(self, trip_id, user_id):
        return bool(user_id) and bool(self._db.query(
            "SELECT 1 FROM saved_trips WHERE trip_id = ? AND user_id = ?",
            (trip_id, user_id)))

    def bookings(self, trip_id):
        """What was booked, by kind. Only for the trip's owner."""
        return {
            kind: {"name": name, "paid": paid}
            for kind, name, paid in self._db.query(
                "SELECT kind, name, paid FROM trip_bookings "
                "WHERE trip_id = ?", (trip_id,))
        }

    def book(self, trip_id, kind, name, paid):
        """Record a booking, replacing an earlier one of the same kind."""
        self._db.execute(
            "INSERT INTO trip_bookings (trip_id, kind, name, paid) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (trip_id, kind) "
            "DO UPDATE SET name = excluded.name, paid = excluded.paid",
            (trip_id, kind, name, paid))

    def unbook(self, trip_id, kind):
        self._db.execute(
            "DELETE FROM trip_bookings WHERE trip_id = ? AND kind = ?",
            (trip_id, kind))

    def packing(self, trip_id):
        """The packing list, or None if it was never changed."""
        rows = self._db.query(
            "SELECT items_json FROM trip_packing WHERE trip_id = ?",
            (trip_id,))
        return json.loads(rows[0][0]) if rows else None

    def pack(self, trip_id, items):
        self._db.execute(
            "INSERT INTO trip_packing (trip_id, items_json) VALUES (?, ?) "
            "ON CONFLICT (trip_id) "
            "DO UPDATE SET items_json = excluded.items_json",
            (trip_id, json.dumps(items)))

    def change_plan(self, trip_id, change):
        """Replace a plan with `change(plan)`; returns the new one.

        Returns None if others kept changing it at the same moment: writing
        only over what was read means no one's edit is silently lost.
        """
        for _ in range(5):
            rows = self._db.query(
                "SELECT plan_json FROM saved_trips WHERE trip_id = ?",
                (trip_id,))
            if not rows:
                return None
            plan = change(json.loads(rows[0][0]))
            if self._db.execute(
                "UPDATE saved_trips SET plan_json = ? "
                "WHERE trip_id = ? AND plan_json = ?",
                (json.dumps(plan, default=str), trip_id, rows[0][0]),
            ):
                return plan
        return None

    def delete_all(self, user_id):
        for trip in self.list_trips(user_id):
            self._delete_extras(trip["trip_id"])
        for store in (self.groups, self.photos, self.reminders):
            store.forget_user(user_id)
        self._db.execute(
            "DELETE FROM trip_packing WHERE trip_id IN "
            "(SELECT trip_id FROM saved_trips WHERE user_id = ?)", (user_id,))
        self._db.execute(
            "DELETE FROM trip_bookings WHERE trip_id IN "
            "(SELECT trip_id FROM saved_trips WHERE user_id = ?)", (user_id,))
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
        deleted = self._db.execute(
            "DELETE FROM saved_trips WHERE trip_id = ? AND user_id = ?",
            (trip_id, user_id or "guest"),
        ) > 0
        if deleted:
            self._db.execute(
                "DELETE FROM trip_bookings WHERE trip_id = ?", (trip_id,))
            self._db.execute(
                "DELETE FROM trip_packing WHERE trip_id = ?", (trip_id,))
            self._delete_extras(trip_id)
        return deleted

    def _delete_extras(self, trip_id):
        self.groups.delete_group(trip_id)
        self.photos.delete_trip(trip_id)
        self.reminders.delete_trip(trip_id)


# Module-level singleton used by the frontend.
trip_store = TripStore(open_database(TRIPS_DB))
