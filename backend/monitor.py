"""Counts what goes wrong and how much AI is used, for the admin page.

Only counts and fixed wording are kept. Log messages are stored as they are
written in the code, without what was filled in, as that can hold people's
trips or keys.
"""

import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone

KEEP_DAYS = 30


def _day(ago=0):
    return f"{datetime.now(timezone.utc) - timedelta(days=ago):%Y-%m-%d}"


def safe_message(record):
    """A log message with "…" for its values; only error types are named."""
    args = record.args if isinstance(record.args, tuple) else (record.args,)
    values = iter(args)

    def fill(match):
        value = next(values, None)
        return type(value).__name__ if isinstance(value, BaseException) else "…"

    text = re.sub(r"%[-\d.]*[srdf]", fill, str(record.msg))
    if record.exc_info and record.exc_info[0]:
        text += f" ({record.exc_info[0].__name__})"
    return text[:300]


class Monitor(logging.Handler):

    def __init__(self, db):
        super().__init__(logging.WARNING)
        self._db = db
        self._here = threading.local()

        def create(conn):
            conn.execute(
                "CREATE TABLE IF NOT EXISTS problems ("
                "day TEXT, source TEXT, message TEXT, level TEXT, "
                "times INTEGER, last_at DOUBLE PRECISION, "
                "PRIMARY KEY (day, source, message))")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS ai_days ("
                "day TEXT, model TEXT, calls INTEGER, failed INTEGER, "
                "tokens INTEGER, PRIMARY KEY (day, model))")
        db.setup(create)

    def _save(self, sql, params):
        """Write, but never let counting get in the way of the real work."""
        if getattr(self._here, "busy", False):
            return
        self._here.busy = True
        try:
            self._db.execute(sql, params)
        except Exception:
            pass
        finally:
            self._here.busy = False

    def emit(self, record):
        """Called for every warning and error the app logs."""
        self._save(
            "INSERT INTO problems (day, source, message, level, times, last_at) "
            "VALUES (?, ?, ?, ?, 1, ?) "
            "ON CONFLICT (day, source, message) DO UPDATE SET "
            "times = problems.times + 1, last_at = excluded.last_at",
            (_day(), record.name.split(".")[-1], safe_message(record),
             "error" if record.levelno >= logging.ERROR else "warning",
             time.time()))

    def ai_call(self, model, ok, tokens):
        self._save(
            "INSERT INTO ai_days (day, model, calls, failed, tokens) "
            "VALUES (?, ?, 1, ?, ?) ON CONFLICT (day, model) DO UPDATE SET "
            "calls = ai_days.calls + 1, "
            "failed = ai_days.failed + excluded.failed, "
            "tokens = ai_days.tokens + excluded.tokens",
            (_day(), model, 0 if ok else 1, tokens))

    def models_today(self):
        return [
            {"model": r[0], "calls": r[1], "failed": r[2], "tokens": r[3]}
            for r in self._db.query(
                "SELECT model, calls, failed, tokens FROM ai_days "
                "WHERE day = ? ORDER BY model", (_day(),))
        ]

    def problems(self, days=7, limit=30):
        """What went wrong lately, newest first."""
        return [
            {"source": r[0], "message": r[1], "level": r[2],
             "times": int(r[3]), "last_at": r[4]}
            for r in self._db.query(
                "SELECT source, message, level, SUM(times), MAX(last_at) "
                "FROM problems WHERE day > ? GROUP BY source, message, level "
                "ORDER BY MAX(last_at) DESC LIMIT ?", (_day(days), limit))
        ]

    def prune(self):
        return sum(self._db.execute(
            f"DELETE FROM {table} WHERE day < ?", (_day(KEEP_DAYS),))
            for table in ("problems", "ai_days"))
