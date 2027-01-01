"""Photos people add to a saved trip, for the trip's owner and group.

They live in the database, so they need no other service, within limits that
keep it on Neon's free plan: 1 GB stored, and 5 GB a month read, after which
Neon pauses the database, and the whole site with it.
"""

import time
import uuid
from datetime import datetime, timezone

MAX_PER_TRIP = 12
MAX_TOTAL_BYTES = 150 * 1024 * 1024
MAX_DAILY_BYTES = 100 * 1024 * 1024


class NoRoom(Exception):
    """`why` is "trip", "everyone" or "today"."""

    def __init__(self, why):
        super().__init__(why)
        self.why = why


class PhotoStore:

    def __init__(self, db):
        self._db = db

        def create(conn):
            # SQLite takes any type name and keeps bytes as they are.
            conn.execute(
                "CREATE TABLE IF NOT EXISTS trip_photos ("
                "photo_id TEXT PRIMARY KEY, trip_id TEXT, user_id TEXT, "
                "size INTEGER, data BYTEA, created_at DOUBLE PRECISION)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS trip_photos_by_trip "
                "ON trip_photos (trip_id)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS photo_traffic ("
                "day TEXT PRIMARY KEY, bytes BIGINT)")
        db.setup(create)

    def photos(self, trip_id, user_id):
        """Oldest first, with the name the group knows whoever added it by."""
        return [
            {"id": r[0], "mine": r[1] == user_id, "by": r[2] or ""}
            for r in self._db.query(
                "SELECT p.photo_id, p.user_id, m.name FROM trip_photos p "
                "LEFT JOIN trip_members m "
                "ON m.trip_id = p.trip_id AND m.user_id = p.user_id "
                "WHERE p.trip_id = ? ORDER BY p.created_at, p.photo_id",
                (trip_id,))
        ]

    def total(self):
        """How many photos there are, and their bytes."""
        count, size = self._db.query(
            "SELECT COUNT(*), COALESCE(SUM(size), 0) FROM trip_photos")[0]
        return count, int(size)

    def check_room(self, trip_id):
        here, total = self._db.query(
            "SELECT COALESCE(SUM(CASE WHEN trip_id = ? THEN 1 ELSE 0 END), 0), "
            "COALESCE(SUM(size), 0) FROM trip_photos", (trip_id,))[0]
        if here >= MAX_PER_TRIP:
            raise NoRoom("trip")
        if total >= MAX_TOTAL_BYTES:
            raise NoRoom("everyone")

    def add(self, trip_id, user_id, data):
        self.check_room(trip_id)
        self._db.execute(
            "INSERT INTO trip_photos "
            "(photo_id, trip_id, user_id, size, data, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (uuid.uuid4().hex, trip_id, user_id, len(data), data, time.time()))

    def read(self, trip_id, photo_id):
        """The JPEG, or None. Counts towards what may be read each day."""
        rows = self._db.query(
            "SELECT size FROM trip_photos WHERE trip_id = ? AND photo_id = ?",
            (trip_id, photo_id))
        if not rows:
            return None
        day = f"{datetime.now(timezone.utc):%Y-%m-%d}"
        self._db.execute(
            "INSERT INTO photo_traffic (day, bytes) VALUES (?, 0) "
            "ON CONFLICT (day) DO NOTHING", (day,))
        if not self._db.execute(
                "UPDATE photo_traffic SET bytes = bytes + ? "
                "WHERE day = ? AND bytes < ?",
                (rows[0][0], day, MAX_DAILY_BYTES)):
            raise NoRoom("today")
        rows = self._db.query(
            "SELECT data FROM trip_photos WHERE photo_id = ?", (photo_id,))
        return bytes(rows[0][0]) if rows else None

    def delete(self, trip_id, photo_id, user_id=None):
        """Delete a photo; with `user_id`, only if that person added it."""
        mine = " AND user_id = ?" if user_id else ""
        return self._db.execute(
            f"DELETE FROM trip_photos WHERE trip_id = ? AND photo_id = ?{mine}",
            (trip_id, photo_id, *([user_id] if user_id else []))) > 0

    def delete_trip(self, trip_id):
        self._db.execute(
            "DELETE FROM trip_photos WHERE trip_id = ?", (trip_id,))

    def forget_user(self, user_id):
        self._db.execute(
            "DELETE FROM trip_photos WHERE user_id = ?", (user_id,))

    def prune(self):
        """Forget how much was read on earlier days."""
        return self._db.execute(
            "DELETE FROM photo_traffic WHERE day < ?",
            (f"{datetime.now(timezone.utc):%Y-%m-%d}",))
