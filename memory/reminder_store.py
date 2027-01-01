"""Who wants reminders for which trip, and the browsers to send them to."""

import json
import time

MAX_DEVICES = 5


class ReminderStore:

    def __init__(self, db):
        self._db = db

        def create(conn):
            conn.execute(
                "CREATE TABLE IF NOT EXISTS trip_reminders ("
                "trip_id TEXT, user_id TEXT, last_sent TEXT DEFAULT '', "
                "PRIMARY KEY (trip_id, user_id))")
            # `endpoint` is the address the browser's maker gave this browser.
            conn.execute(
                "CREATE TABLE IF NOT EXISTS push_devices ("
                "endpoint TEXT PRIMARY KEY, user_id TEXT, keys_json TEXT, "
                "created_at DOUBLE PRECISION)")
            # The site's own signing key. Browsers only accept messages from
            # the key they subscribed with, so it must never change.
            conn.execute(
                "CREATE TABLE IF NOT EXISTS push_key ("
                "id INTEGER PRIMARY KEY, private_key TEXT)")
        db.setup(create)

    def signing_key(self, make):
        """The stored key; `make()` provides one the first time."""
        for _ in range(2):
            rows = self._db.query("SELECT private_key FROM push_key")
            if rows:
                return rows[0][0]
            self._db.execute(
                "INSERT INTO push_key (id, private_key) VALUES (1, ?) "
                "ON CONFLICT (id) DO NOTHING", (make(),))
        return self._db.query("SELECT private_key FROM push_key")[0][0]

    def wants(self, trip_id, user_id):
        return bool(self._db.query(
            "SELECT 1 FROM trip_reminders WHERE trip_id = ? AND user_id = ?",
            (trip_id, user_id)))

    def turn_on(self, trip_id, user_id, endpoint, keys):
        # A browser belongs to whoever used it last.
        self._db.execute(
            "INSERT INTO push_devices (endpoint, user_id, keys_json, created_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (endpoint) DO UPDATE SET "
            "user_id = excluded.user_id, keys_json = excluded.keys_json, "
            "created_at = excluded.created_at",
            (endpoint, user_id, json.dumps(keys), time.time()))
        for old in self.devices(user_id)[MAX_DEVICES:]:
            self.forget_device(old["endpoint"])
        self._db.execute(
            "INSERT INTO trip_reminders (trip_id, user_id) VALUES (?, ?) "
            "ON CONFLICT (trip_id, user_id) DO NOTHING", (trip_id, user_id))

    def turn_off(self, trip_id, user_id):
        self._db.execute(
            "DELETE FROM trip_reminders WHERE trip_id = ? AND user_id = ?",
            (trip_id, user_id))

    def devices(self, user_id):
        """A person's browsers, newest first."""
        return [
            {"endpoint": r[0], "keys": json.loads(r[1])}
            for r in self._db.query(
                "SELECT endpoint, keys_json FROM push_devices "
                "WHERE user_id = ? ORDER BY created_at DESC, endpoint",
                (user_id,))
        ]

    def forget_device(self, endpoint):
        self._db.execute(
            "DELETE FROM push_devices WHERE endpoint = ?", (endpoint,))

    def waiting(self, today):
        """(trip id, user id) pairs not yet dealt with today."""
        return self._db.query(
            "SELECT trip_id, user_id FROM trip_reminders "
            "WHERE last_sent <> ? ORDER BY trip_id, user_id", (today,))

    def claim(self, trip_id, user_id, today):
        """True for one caller a day, so nobody is reminded twice."""
        return self._db.execute(
            "UPDATE trip_reminders SET last_sent = ? "
            "WHERE trip_id = ? AND user_id = ? AND last_sent <> ?",
            (today, trip_id, user_id, today)) > 0

    def delete_trip(self, trip_id):
        self._db.execute(
            "DELETE FROM trip_reminders WHERE trip_id = ?", (trip_id,))

    def forget_user(self, user_id):
        self._db.execute(
            "DELETE FROM trip_reminders WHERE user_id = ?", (user_id,))
        self._db.execute(
            "DELETE FROM push_devices WHERE user_id = ?", (user_id,))
