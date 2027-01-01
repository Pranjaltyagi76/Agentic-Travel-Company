"""Keeps the queue of plans moving, whether or not anyone is watching.

Plans wait in line in the database (see RunService.start_next). Whoever has a
plan open moves the line along, and so does a job of its own: on Vercel a
request ends with its reply, so asking for a plan also calls
/api/jobs/work, which stays at it until the line is empty. It ends before
Vercel's time limit and calls itself again if there is more to do.
"""

import os
import time
import uuid

import requests

from config.logging_config import get_logger

logger = get_logger(__name__)

WORK_SECONDS = 240    # Vercel stops a request after 300.
POLL_SECONDS = 2
LEASE_SECONDS = 30


class Jobs:

    def __init__(self, service, db, site):
        self._service = service
        self._db = db
        self._site = site

        def create(conn):
            # Its one row says who is moving the line, so only one job does.
            conn.execute(
                "CREATE TABLE IF NOT EXISTS queue_worker ("
                "id INTEGER PRIMARY KEY, owner TEXT, until DOUBLE PRECISION)")
            conn.execute(
                "INSERT INTO queue_worker (id, owner, until) VALUES (1, '', 0) "
                "ON CONFLICT (id) DO NOTHING")
        db.setup(create)

    def wake(self):
        """Have waiting plans worked on. Never fails: viewers help too."""
        try:
            secret = os.getenv("CRON_SECRET")
            if not (os.getenv("VERCEL") and secret):
                self._service.start_next()
                return
            try:
                requests.post(
                    f"{self._site}/api/jobs/work", timeout=(3, 0.5),
                    headers={"Authorization": f"Bearer {secret}"})
            except requests.ReadTimeout:
                pass   # It is at work; there is no need to wait for it.
        except Exception as exc:
            logger.warning("Could not wake the queue: %s", type(exc).__name__)

    def work(self):
        """Move the line along until it is empty or time is nearly up."""
        owner, stop = uuid.uuid4().hex, time.monotonic() + WORK_SECONDS
        if not self._hold(owner):
            return
        try:
            while time.monotonic() < stop and self._service.store.unfinished():
                if not self._hold(owner):
                    return
                self._service.start_next()
                time.sleep(POLL_SECONDS)
        finally:
            self._db.execute(
                "UPDATE queue_worker SET until = 0 WHERE owner = ?", (owner,))
        # Out of time, or a plan came in just before we let go.
        if self._service.store.unfinished():
            self.wake()

    def _hold(self, owner):
        now = time.time()
        return self._db.execute(
            "UPDATE queue_worker SET owner = ?, until = ? "
            "WHERE owner = ? OR until < ?",
            (owner, now + LEASE_SECONDS, owner, now)) > 0
