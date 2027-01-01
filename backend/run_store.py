"""Tables behind the API: one row per run, plus a log of its progress events.

The run's actual state (requirements, flights, itinerary...) lives in the
graph's checkpoints. These tables hold what the API needs around it: whether
someone is working on the run, what the user decided, and what to show live.
"""

import json
import time
import uuid
from typing import NamedTuple

from config.database import add_column

RUNNING = "running"
AWAITING_REVIEW = "awaiting_review"
APPROVED = "approved"
FAILED = "failed"


class LeaseLost(Exception):
    """Another worker has taken over this run."""


class Run(NamedTuple):
    run_id: str
    query: str
    status: str
    error: str
    attempts: int
    decision: dict
    usage: dict
    lease_until: float
    user_id: str
    details: dict


class Waiting(NamedTuple):
    """A run that isn't finished: in line, or leased and being worked on."""
    run_id: str
    lease_until: float


class RunStore:

    def __init__(self, db):
        self._db = db

        def create(conn):
            conn.execute(
                "CREATE TABLE IF NOT EXISTS runs ("
                "run_id TEXT PRIMARY KEY, created_at DOUBLE PRECISION, "
                "query TEXT, status TEXT, error TEXT, attempts INTEGER, "
                "decision_json TEXT, usage_json TEXT, "
                "lease_owner TEXT, lease_until DOUBLE PRECISION)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS run_events ("
                "run_id TEXT, seq INTEGER, event_json TEXT, "
                "PRIMARY KEY (run_id, seq))"
            )
            add_column(conn, "runs", "user_id", "TEXT DEFAULT ''")
            add_column(conn, "runs", "details_json", "TEXT DEFAULT '{}'")
            # When it joined the line, was first worked on, and settled.
            for column in ("queued_at", "started_at", "settled_at"):
                add_column(conn, "runs", column, "DOUBLE PRECISION DEFAULT 0")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS runs_by_user ON runs (user_id)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS runs_by_status ON runs (status)")

        db.setup(create)

    def create(self, query, user_id="", details=None):
        """Record a new run for a user; only they can see it.

        `details` are requirements they filled in themselves.
        """
        run_id = uuid.uuid4().hex
        self._db.execute(
            "INSERT INTO runs (run_id, created_at, query, status, error, "
            "attempts, decision_json, usage_json, lease_owner, lease_until, "
            "user_id, details_json, queued_at) "
            "VALUES (?, ?, ?, ?, '', 0, '{}', '{}', '', 0, ?, ?, ?)",
            (run_id, time.time(), query, RUNNING, user_id,
             json.dumps(details or {}), time.time()),
        )
        return run_id

    def older_than(self, seconds, limit):
        """Ids of runs created over `seconds` ago, oldest first."""
        return [row[0] for row in self._db.query(
            "SELECT run_id FROM runs WHERE created_at < ? "
            "ORDER BY created_at LIMIT ?", (time.time() - seconds, limit))]

    def runs_of(self, user_id):
        return [row[0] for row in self._db.query(
            "SELECT run_id FROM runs WHERE user_id = ?", (user_id,))]

    def delete(self, run_id):
        self._db.execute("DELETE FROM run_events WHERE run_id = ?", (run_id,))
        self._db.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))

    def get(self, run_id):
        rows = self._db.query(
            "SELECT run_id, query, status, error, attempts, decision_json, "
            "usage_json, lease_until, user_id, details_json FROM runs "
            "WHERE run_id = ?",
            (run_id,),
        )
        if not rows:
            return None
        *head, decision, usage, lease_until, user_id, details = rows[0]
        return Run(*head, json.loads(decision), json.loads(usage),
                   lease_until, user_id or "", json.loads(details or "{}"))

    # ── User actions ──────────────────────────────────────────────────────
    # Each is one conditional UPDATE, so a double click or a second tab can't
    # apply it twice.

    def decide(self, run_id, decision):
        return self._db.execute(
            "UPDATE runs SET status = ?, decision_json = ?, attempts = 0, "
            "queued_at = ? WHERE run_id = ? AND status = ?",
            (RUNNING, json.dumps(decision), time.time(), run_id,
             AWAITING_REVIEW),
        ) > 0

    def retry(self, run_id):
        return self._db.execute(
            "UPDATE runs SET status = ?, error = '', attempts = 0, "
            "queued_at = ? WHERE run_id = ? AND status = ?",
            (RUNNING, time.time(), run_id, FAILED),
        ) > 0

    # ── The line ──────────────────────────────────────────────────────────

    def unfinished(self):
        """Runs being worked on or waiting, in the order they were asked."""
        return [Waiting(*row) for row in self._db.query(
            "SELECT run_id, lease_until FROM runs WHERE status = ? "
            "ORDER BY queued_at, run_id", (RUNNING,))]

    def recent(self, since):
        """How runs asked for after `since` went, newest first."""
        rows = self._db.query(
            "SELECT status, error, queued_at, started_at, settled_at FROM runs "
            "WHERE queued_at > ? ORDER BY queued_at DESC", (since,))
        return [{
            "status": status, "error": error, "asked_at": queued,
            "waited": round(started - queued) if started >= queued else None,
            "took": (round(settled - started)
                     if settled >= started >= queued else None),
        } for status, error, queued, started, settled in rows]

    # ── Lease ─────────────────────────────────────────────────────────────
    # Whoever holds the lease works on the run. It has to be renewed, so if
    # the server dies or is frozen the run becomes available again.

    def acquire(self, run_id, owner, seconds, max_attempts):
        now = time.time()
        return self._db.execute(
            "UPDATE runs SET lease_owner = ?, lease_until = ?, "
            "started_at = CASE WHEN attempts = 0 THEN ? ELSE started_at END, "
            "attempts = attempts + 1 WHERE run_id = ? AND status = ? "
            "AND lease_until < ? AND attempts < ?",
            (owner, now + seconds, now, run_id, RUNNING, now, max_attempts),
        ) > 0

    def give_up(self, run_id, error, max_attempts):
        """Fail a run that keeps getting cut off instead of looping forever."""
        self._db.execute(
            "UPDATE runs SET status = ?, error = ? WHERE run_id = ? "
            "AND status = ? AND lease_until < ? AND attempts >= ?",
            (FAILED, error, run_id, RUNNING, time.time(), max_attempts),
        )

    def renew(self, run_id, owner, seconds, usage):
        if not self._db.execute(
            "UPDATE runs SET lease_until = ?, usage_json = ? "
            "WHERE run_id = ? AND lease_owner = ?",
            (time.time() + seconds, json.dumps(usage), run_id, owner),
        ):
            raise LeaseLost

    def settle(self, run_id, owner, status, usage, error=""):
        """Finish this stretch of work and release the lease."""
        if not self._db.execute(
            "UPDATE runs SET status = ?, error = ?, usage_json = ?, "
            "lease_owner = '', lease_until = 0, settled_at = ? "
            "WHERE run_id = ? AND lease_owner = ?",
            (status, error, json.dumps(usage), time.time(), run_id, owner),
        ):
            raise LeaseLost

    # ── Progress events ───────────────────────────────────────────────────

    def add_event(self, run_id, seq, event):
        self._db.execute(
            "INSERT INTO run_events (run_id, seq, event_json) "
            "VALUES (?, ?, ?)",
            (run_id, seq, json.dumps(event, default=str)),
        )

    def last_seq(self, run_id):
        return self._db.query(
            "SELECT COALESCE(MAX(seq), 0) FROM run_events WHERE run_id = ?",
            (run_id,),
        )[0][0]

    def events(self, run_id, after=0):
        """(seq, event JSON) pairs newer than `after`."""
        return self._db.query(
            "SELECT seq, event_json FROM run_events "
            "WHERE run_id = ? AND seq > ? ORDER BY seq", (run_id, after),
        )
