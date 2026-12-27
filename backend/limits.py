"""Daily limits, so the free AI quota lasts and is shared fairly.

Each person can start TRIPS_PER_DAY new trips and ask for changes
CHANGES_PER_DAY times a day. Everyone together can spend about DAILY_AI_CALLS
AI calls, an estimate kept under Groq's free tier of 100 requests a day for
each of the two models. Days are UTC days: they start at 5:30 am in India.
"""

import os
from datetime import datetime, timedelta, timezone

# AI calls each action costs, measured on real trips.
COSTS = {"trip": 8, "change": 5, "retry": 4}
EVERYONE = "*"


def _env_int(name, default):
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


class LimitReached(Exception):

    def __init__(self, limit, resets_at):
        super().__init__(limit)
        self.limit = limit          # "trips", "changes" or "everyone"
        self.resets_at = resets_at


class Limits:

    def __init__(self, db, trips=None, changes=None, daily_calls=None,
                 now=lambda: datetime.now(timezone.utc)):
        self._db = db
        self.trips = trips if trips is not None else _env_int("TRIPS_PER_DAY", 3)
        self.changes = (changes if changes is not None
                        else _env_int("CHANGES_PER_DAY", 10))
        self.daily_calls = (daily_calls if daily_calls is not None
                            else _env_int("DAILY_AI_CALLS", 170))
        self._now = now
        db.setup(lambda conn: conn.execute(
            "CREATE TABLE IF NOT EXISTS usage_days ("
            "day TEXT, user_id TEXT, trips INTEGER, changes INTEGER, "
            "ai_calls INTEGER, PRIMARY KEY (day, user_id))"))

    def _day(self):
        return self._now().date().isoformat()

    def resets_at(self):
        tomorrow = self._now().date() + timedelta(days=1)
        return datetime(tomorrow.year, tomorrow.month, tomorrow.day,
                        tzinfo=timezone.utc).isoformat()

    def _used(self, user_id):
        rows = self._db.query(
            "SELECT trips, changes, ai_calls FROM usage_days "
            "WHERE day = ? AND user_id = ?", (self._day(), user_id))
        return rows[0] if rows else (0, 0, 0)

    def _take(self, user_id, column, amount, limit):
        """Add `amount` unless that would pass `limit`; True if added."""
        day = self._day()
        self._db.execute(
            "INSERT INTO usage_days (day, user_id, trips, changes, ai_calls) "
            "VALUES (?, ?, 0, 0, 0) ON CONFLICT (day, user_id) DO NOTHING",
            (day, user_id))
        return self._db.execute(
            f"UPDATE usage_days SET {column} = {column} + ? "
            f"WHERE day = ? AND user_id = ? AND {column} + ? <= ?",
            (amount, day, user_id, amount, limit)) > 0

    def _give_back(self, user_id, column, amount):
        self._db.execute(
            f"UPDATE usage_days SET {column} = {column} - ? "
            f"WHERE day = ? AND user_id = ? AND {column} >= ?",
            (amount, self._day(), user_id, amount))

    def spend(self, user_id, action):
        """Count an action against today's limits, or raise LimitReached."""
        own = {"trip": ("trips", self.trips),
               "change": ("changes", self.changes)}.get(action)
        if own and not self._take(user_id, own[0], 1, own[1]):
            raise LimitReached(own[0], self.resets_at())
        if not self._take(EVERYONE, "ai_calls", COSTS[action], self.daily_calls):
            if own:
                self._give_back(user_id, own[0], 1)
            raise LimitReached("everyone", self.resets_at())

    def refund(self, user_id, action):
        """Undo spend() for an action that didn't go ahead."""
        own = {"trip": "trips", "change": "changes"}.get(action)
        if own:
            self._give_back(user_id, own, 1)
        self._give_back(EVERYONE, "ai_calls", COSTS[action])

    def prune(self, keep_days=30):
        """Drop usage older than `keep_days`."""
        first = (self._now().date() - timedelta(days=keep_days)).isoformat()
        return self._db.execute("DELETE FROM usage_days WHERE day < ?", (first,))

    def status(self, user_id):
        trips, changes, _ = self._used(user_id)
        calls = self._used(EVERYONE)[2]
        return {
            "trips_left": max(self.trips - trips, 0),
            "changes_left": max(self.changes - changes, 0),
            "trips_per_day": self.trips,
            "changes_per_day": self.changes,
            "paused": calls + COSTS["trip"] > self.daily_calls,
            "resets_at": self.resets_at(),
        }
