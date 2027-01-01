"""The people going on a saved trip together: who, their votes, their costs.

A group belongs to a saved trip (memory/trip_store.py) and its tables live in
the same database. Two different secrets open a trip: its id shows the plan to
anyone who has the link, while the invite code also lets them join. Members
are known to each other by a member id and the name they chose, never by
their user id or email.
"""

import json
import secrets
import time
import uuid

MAX_MEMBERS = 20
MAX_EXPENSES = 300


class GroupFull(Exception):
    """No room for another member or expense."""


class GroupStore:

    def __init__(self, db):
        self._db = db

        def create(conn):
            conn.execute(
                "CREATE TABLE IF NOT EXISTS trip_invites ("
                "trip_id TEXT PRIMARY KEY, code TEXT)")
            # Someone who left stays, marked gone, while costs mention them.
            # user_id is NULL once their account is deleted.
            conn.execute(
                "CREATE TABLE IF NOT EXISTS trip_members ("
                "member_id TEXT PRIMARY KEY, trip_id TEXT, user_id TEXT, "
                "name TEXT, joined_at DOUBLE PRECISION, "
                "gone INTEGER DEFAULT 0, UNIQUE (trip_id, user_id))")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS trip_members_by_user "
                "ON trip_members (user_id)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS trip_votes ("
                "trip_id TEXT, member_id TEXT, kind TEXT, choice INTEGER, "
                "PRIMARY KEY (trip_id, member_id, kind))")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS trip_expenses ("
                "expense_id TEXT PRIMARY KEY, trip_id TEXT, kind TEXT, "
                "title TEXT, amount BIGINT, paid_by TEXT, split_json TEXT, "
                "added_by TEXT, created_at DOUBLE PRECISION)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS trip_expenses_by_trip "
                "ON trip_expenses (trip_id)")
        db.setup(create)

    # ── Members ───────────────────────────────────────────────────────────

    def member_id(self, trip_id, user_id):
        """This person's id in the group, or None if they aren't in it."""
        rows = self._db.query(
            "SELECT member_id FROM trip_members "
            "WHERE trip_id = ? AND user_id = ? AND gone = 0",
            (trip_id, user_id))
        return rows[0][0] if rows else None

    def invite_code(self, trip_id):
        rows = self._db.query(
            "SELECT code FROM trip_invites WHERE trip_id = ?", (trip_id,))
        return rows[0][0] if rows else None

    def new_invite(self, trip_id):
        """Make an invite code; an earlier one stops working."""
        self._db.execute(
            "INSERT INTO trip_invites (trip_id, code) VALUES (?, ?) "
            "ON CONFLICT (trip_id) DO UPDATE SET code = excluded.code",
            (trip_id, secrets.token_urlsafe(16)))

    def join(self, trip_id, user_id, name):
        """Add someone. Coming back, they are the same member as before."""
        others = self._db.query(
            "SELECT COUNT(*) FROM trip_members "
            "WHERE trip_id = ? AND gone = 0 AND user_id <> ?",
            (trip_id, user_id))[0][0]
        if others >= MAX_MEMBERS:
            raise GroupFull
        self._db.execute(
            "INSERT INTO trip_members "
            "(member_id, trip_id, user_id, name, joined_at, gone) "
            "VALUES (?, ?, ?, ?, ?, 0) ON CONFLICT (trip_id, user_id) "
            "DO UPDATE SET name = excluded.name, gone = 0",
            (uuid.uuid4().hex, trip_id, user_id, name, time.time()))

    def remove(self, trip_id, member_id):
        """Take someone out, keeping their name only if costs mention them."""
        self._db.execute(
            "DELETE FROM trip_votes WHERE trip_id = ? AND member_id = ?",
            (trip_id, member_id))
        if any(member_id in (e["paid_by"], e["added_by"], *e["split_between"])
               for e in self._expenses(trip_id)):
            return self._db.execute(
                "UPDATE trip_members SET gone = 1 "
                "WHERE trip_id = ? AND member_id = ?", (trip_id, member_id))
        return self._db.execute(
            "DELETE FROM trip_members WHERE trip_id = ? AND member_id = ?",
            (trip_id, member_id))

    def trips_of(self, user_id):
        """Trips of other people's that someone joined, newest first."""
        return [
            {"trip_id": r[0], "destination": r[1], "created_at": r[2],
             "joined": True}
            for r in self._db.query(
                "SELECT s.trip_id, s.destination, s.created_at "
                "FROM trip_members m "
                "JOIN saved_trips s ON s.trip_id = m.trip_id "
                "WHERE m.user_id = ? AND m.gone = 0 AND s.user_id <> ? "
                "ORDER BY m.joined_at DESC", (user_id, user_id))
        ]

    # ── Votes and costs ───────────────────────────────────────────────────

    def vote(self, trip_id, member_id, kind, option):
        """One vote each for a flight and a hotel; None takes it back."""
        if option is None:
            self._db.execute(
                "DELETE FROM trip_votes "
                "WHERE trip_id = ? AND member_id = ? AND kind = ?",
                (trip_id, member_id, kind))
        else:
            self._db.execute(
                "INSERT INTO trip_votes (trip_id, member_id, kind, choice) "
                "VALUES (?, ?, ?, ?) ON CONFLICT (trip_id, member_id, kind) "
                "DO UPDATE SET choice = excluded.choice",
                (trip_id, member_id, kind, option))

    def _expenses(self, trip_id):
        return [
            {"id": r[0], "kind": r[1], "title": r[2], "amount": r[3],
             "paid_by": r[4], "split_between": json.loads(r[5]),
             "added_by": r[6]}
            for r in self._db.query(
                "SELECT expense_id, kind, title, amount, paid_by, split_json, "
                "added_by FROM trip_expenses WHERE trip_id = ? "
                "ORDER BY created_at, expense_id", (trip_id,))
        ]

    def add_expense(self, trip_id, added_by, kind, title, amount, paid_by,
                    split_between):
        if len(self._expenses(trip_id)) >= MAX_EXPENSES:
            raise GroupFull
        self._db.execute(
            "INSERT INTO trip_expenses (expense_id, trip_id, kind, title, "
            "amount, paid_by, split_json, added_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uuid.uuid4().hex, trip_id, kind, title, amount, paid_by,
             json.dumps(split_between), added_by, time.time()))

    def delete_expense(self, trip_id, expense_id, added_by=None):
        """Delete a cost; with `added_by`, only if that member added it."""
        mine = " AND added_by = ?" if added_by else ""
        return self._db.execute(
            f"DELETE FROM trip_expenses WHERE trip_id = ? AND expense_id = ?{mine}",
            (trip_id, expense_id, *([added_by] if added_by else []))) > 0

    # ── The whole group ───────────────────────────────────────────────────

    def group(self, trip_id, user_id):
        """Everything a member may see, or None for anyone else."""
        me = self.member_id(trip_id, user_id)
        if me is None:
            return None
        rows = self._db.query(
            "SELECT m.member_id, m.name, m.gone, "
            "CASE WHEN m.user_id = s.user_id THEN 1 ELSE 0 END "
            "FROM trip_members m JOIN saved_trips s ON s.trip_id = m.trip_id "
            "WHERE m.trip_id = ? ORDER BY m.joined_at, m.member_id",
            (trip_id,))
        group = {
            "me": me,
            "members": [
                {"id": r[0], "name": r[1], "gone": bool(r[2]),
                 "owner": bool(r[3])} for r in rows],
            "votes": [
                {"member": r[0], "kind": r[1], "option": r[2]}
                for r in self._db.query(
                    "SELECT member_id, kind, choice FROM trip_votes "
                    "WHERE trip_id = ?", (trip_id,))],
            "expenses": self._expenses(trip_id),
        }
        if any(m["id"] == me and m["owner"] for m in group["members"]):
            group["invite"] = self.invite_code(trip_id)
        return group

    # ── Deleting ──────────────────────────────────────────────────────────

    def delete_group(self, trip_id):
        for table in ("trip_invites", "trip_members", "trip_votes",
                      "trip_expenses"):
            self._db.execute(
                f"DELETE FROM {table} WHERE trip_id = ?", (trip_id,))

    def forget_user(self, user_id):
        """Leave every group; costs others share keep a nameless member."""
        for trip_id, member_id in self._db.query(
                "SELECT trip_id, member_id FROM trip_members "
                "WHERE user_id = ?", (user_id,)):
            self.remove(trip_id, member_id)
        self._db.execute(
            "UPDATE trip_members SET user_id = NULL, name = ? "
            "WHERE user_id = ?", ("Former member", user_id))
