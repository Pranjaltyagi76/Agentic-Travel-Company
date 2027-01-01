"""HTTP API for the travel company.

    uvicorn backend.main:app --no-access-log

A trip goes: POST /api/runs, then GET /api/runs/{id}/stream until its `end`
event, then POST /api/runs/{id}/decision. After asking for a revision, open
the stream again.

Planning needs a Google sign-in (see backend/accounts.py), and a plan is
only ever shown to the person who asked for it. Saved trips are the way to
share one: anyone with a trip's id can read it, and people its owner invites
can join its group, to vote and share costs. Ids are full random uuid4
hex, so don't log them.
"""

import asyncio
import json
import logging
import os
import secrets
import time
from typing import Annotated, Literal

from fastapi import (
    Cookie, Depends, FastAPI, Header, HTTPException, Path, Query, Request,
    Response)
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, BeforeValidator, Field, StringConstraints

from agents.revision_agent import MAX_REVISIONS
from backend.admin import is_admin, overview
from backend.accounts import (
    LOGIN_COOKIE, LOGIN_SECONDS, SESSION_COOKIE, SESSION_SECONDS,
    AccountStore, GoogleConfig, SignInFailed, User, google_identity,
    google_login_url)
from backend.jobs import Jobs
from backend.limits import LimitReached, Limits
from backend.monitor import Monitor
from backend.photos import MAX_UPLOAD, BadPhoto, shrink
from backend.places import locate_plan
from backend.reminders import (
    Subscription, new_key, public_key, send_reminders)
from backend.run_service import RunService, public_plan
from backend.run_store import APPROVED, AWAITING_REVIEW, RUNNING
from backend.trip_edits import (
    CantEdit, Choice, DayPlan, PackingList, choose, edit_day)
from backend.trip_group import Expense, Joining, NewInvite, Vote
from config.logging_config import get_logger
from config.metrics import call_listeners
from memory.company_memory import add_trip_memory, forget_user
from memory.group_store import GroupFull
from memory.photo_store import NoRoom
from state.trip_details import TripDetails

logger = get_logger(__name__)

POLL_SECONDS = 0.5
PING_SECONDS = 15

# Plans are kept this long; saved trips are copies and stay until deleted.
KEEP_RUNS_DAYS = 30
CLEANUP_BATCH = 200

# End the stream before Vercel's 300-second limit does. The browser reconnects
# by itself and continues after the last event it saw.
MAX_STREAM_SECONDS = 240

Id = Annotated[str, Path(pattern="^[0-9a-f]{32}$")]
SessionCookie = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]

LIMIT_MESSAGES = {
    "trips": "You've reached today's limit of new trips.",
    "changes": "You've reached today's limit of changes.",
    "everyone": "Planning is paused for everyone until tomorrow: today's "
                "free AI quota is used up.",
    "stopped": "Planning is paused for everyone at the moment.",
}


# Postgres text can't hold NUL characters.
_drop_nul = BeforeValidator(
    lambda v: v.replace("\0", "") if isinstance(v, str) else v)


class NewRun(BaseModel):
    query: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=3, max_length=1000), _drop_nul]
    # Filled in beside the request; these beat what the words say.
    details: TripDetails = TripDetails()


class Decision(BaseModel):
    decision: Literal["approve", "revise"]
    comments: Annotated[str, StringConstraints(
        strip_whitespace=True, max_length=1000), _drop_nul] = ""


class Booking(BaseModel):
    """Something the traveller booked themselves, on another site."""
    name: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=1, max_length=120), _drop_nul]
    # Rupees, for everyone together.
    paid: Annotated[int, Field(gt=0, le=100_000_000)]


class Planning(BaseModel):
    stopped: bool


class NewTrip(BaseModel):
    run_id: Annotated[str, StringConstraints(pattern="^[0-9a-f]{32}$")]


def _sse(event, data, event_id=None):
    prefix = f"id: {event_id}\n" if event_id else ""
    return f"{prefix}event: {event}\ndata: {data}\n\n"


def create_app(service, trips, db, google=None, accounts=None, limits=None,
               jobs=None, monitor=None):
    google = google or GoogleConfig.from_env()
    accounts = accounts or AccountStore(db)
    limits = limits or Limits(db)
    jobs = jobs or Jobs(service, db, google.public_url)
    monitor = monitor or Monitor(db)

    app = FastAPI(
        title="AI Travel Company API",
        docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json",
    )

    @app.middleware("http")
    async def same_site_only(request, call_next):
        # Besides SameSite cookies: changes must come from the site itself.
        origin = request.headers.get("origin")
        if (request.method not in ("GET", "HEAD", "OPTIONS")
                and origin and origin != google.public_url):
            return JSONResponse({"detail": "Requests must come from the site"}, 403)
        try:
            return await call_next(request)
        except Exception:
            # Named by its pattern, as the address itself can hold an id.
            route = getattr(request.scope.get("route"), "path", "a request")
            logger.exception(f"{request.method} {route} failed")
            raise

    @app.exception_handler(LimitReached)
    def limit_reached(request, exc):
        return JSONResponse({
            "detail": LIMIT_MESSAGES[exc.limit],
            "limit": exc.limit,
            "resets_at": exc.resets_at,
        }, 429)

    def current_user(session: SessionCookie = None):
        return accounts.user_for(session)

    def signed_in(user: Annotated[User | None, Depends(current_user)]):
        if user is None:
            raise HTTPException(401, "Sign in to continue")
        return user

    Me = Annotated[User, Depends(signed_in)]

    def only_admin(user: Me):
        if not is_admin(user):
            raise HTTPException(404, "Not found")

    @app.exception_handler(RequestValidationError)
    def invalid_request(request, exc):
        # The default reply repeats the input, which fails if it isn't text.
        problem = exc.errors()[0]
        return JSONResponse(
            {"detail": f"{problem['loc'][-1]}: {problem['msg']}"}, 422)

    def find_run(run_id, user):
        run = service.store.get(run_id)
        # Someone else's plan looks the same as one that doesn't exist.
        if run is None or run.user_id != user.user_id:
            raise HTTPException(404, "Trip plan not found")
        return run

    def current_plan(run, trip_id):
        """A run's plan, with what its owner changed after approving it."""
        saved = (trips.get_trip(trip_id)
                 if trip_id and run.status == APPROVED else None)
        if saved and saved.get("edited"):
            return public_plan(saved)
        return service.plan(run.run_id)

    def finished_plan(run_id, user):
        run = find_run(run_id, user)
        if run.status not in (AWAITING_REVIEW, APPROVED):
            raise HTTPException(409, "This trip plan isn't ready yet")
        return current_plan(run, trips.trip_for_run(user.user_id, run_id))

    def on_trip(trip_id, user):
        """Photos and reminders, for the people going."""
        going = (trip_id and user
                 and trips.can_join_in(trip_id, user.user_id))
        return {
            "photos": trips.photos.photos(
                trip_id, user.user_id) if going else None,
            "reminders": bool(going) and trips.reminders.wants(
                trip_id, user.user_id),
        }

    def pdf(plan):
        # Imported here because it is slow to load and rarely needed.
        from backend.pdf_export import build_travel_pdf, pdf_filename

        return Response(
            build_travel_pdf(plan), media_type="application/pdf",
            headers={"Content-Disposition":
                     f'attachment; filename="{pdf_filename(plan)}"'},
        )

    def calendar(plan, source):
        from backend.calendar_export import build_calendar   # Slow, as above.

        text = build_calendar(plan, source)
        if text is None:
            raise HTTPException(409, "This trip has no dates to put in")
        return Response(
            text, media_type="text/calendar; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="trip.ics"'})

    @app.get("/api/health")
    def health():
        try:
            db.query("SELECT 1")
        except Exception as exc:
            logger.error("Database unavailable: %s", exc)
            return JSONResponse({"status": "database unavailable"}, 503)
        return {"status": "ok"}

    # ── Accounts ──────────────────────────────────────────────────────────

    def cookie(response, name, value, max_age, path="/"):
        response.set_cookie(
            name, value, max_age=max_age, path=path, httponly=True,
            samesite="lax", secure=google.secure)

    @app.get("/api/auth/login")
    def login(next: str = "/"):
        """Send the browser to Google; it comes back to /api/auth/callback."""
        if not google.enabled:
            raise HTTPException(503, "Sign-in isn't set up on this server")
        state, verifier = accounts.start_login(next)
        response = RedirectResponse(
            google_login_url(google, state, verifier), 302)
        cookie(response, LOGIN_COOKIE, state, LOGIN_SECONDS, "/api/auth")
        return response

    @app.get("/api/auth/callback")
    def callback(state: str = "", code: str = "", error: str = "",
                 login_state: Annotated[
                     str | None, Cookie(alias=LOGIN_COOKIE)] = None):
        def back(path):
            response = RedirectResponse(path, 303)
            response.delete_cookie(LOGIN_COOKIE, path="/api/auth")
            return response

        # The cookie proves this browser started this login.
        if not (state and login_state
                and secrets.compare_digest(state, login_state)):
            return back("/?signin=failed")
        attempt = accounts.finish_login(state)
        if error or attempt is None:
            return back("/?signin=" + ("cancelled" if error else "failed"))
        verifier, next_path = attempt
        try:
            google_sub, email, name = google_identity(google, code, verifier)
        except SignInFailed as exc:
            logger.warning("Google sign-in failed: %s", exc)
            return back("/?signin=failed")

        user_id = accounts.upsert_user(google_sub, email, name)
        response = back(next_path)
        cookie(response, SESSION_COOKIE, accounts.new_session(user_id),
               SESSION_SECONDS)
        return response

    @app.post("/api/auth/logout", status_code=204)
    def logout(session: SessionCookie = None):
        accounts.end_session(session)
        response = Response(status_code=204)
        response.delete_cookie(SESSION_COOKIE, path="/")
        return response

    @app.get("/api/me")
    def me(user: Annotated[User | None, Depends(current_user)]):
        """Who is signed in, if anyone, and what they can still do today."""
        return {
            "signin_available": google.enabled,
            "trips_per_day": limits.trips,
            "user": user and {"name": user.name, "email": user.email},
            "limits": user and limits.status(user.user_id),
            "admin": is_admin(user),
        }

    @app.delete("/api/me", status_code=204)
    def delete_me(user: Me):
        """Delete the account and everything kept for it."""
        for run_id in service.store.runs_of(user.user_id):
            service.forget(run_id)
        trips.delete_all(user.user_id)
        forget_user(user.user_id)
        accounts.delete_user(user.user_id)
        response = Response(status_code=204)
        response.delete_cookie(SESSION_COOKIE, path="/")
        return response

    # ── Planning ──────────────────────────────────────────────────────────

    @app.post("/api/runs", status_code=201)
    def create_run(body: NewRun, user: Me):
        """Record a trip request, which waits in line for the agents."""
        limits.spend(user.user_id, "trip")
        run_id = service.store.create(
            body.query, user.user_id, body.details.requirements())
        jobs.wake()
        return {"run_id": run_id, "status": RUNNING}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: Id, user: Me):
        run = find_run(run_id, user)
        trip_id = trips.trip_for_run(user.user_id, run_id)
        plan = current_plan(run, trip_id)
        return {
            "run_id": run_id,
            "query": run.query,
            "status": run.status,
            "error": run.error,
            "usage": run.usage,
            "revisions_left": MAX_REVISIONS - plan.get("revision_count", 0),
            "saved_trip_id": trip_id,
            "bookings": trips.bookings(trip_id) if trip_id else {},
            "packing": trips.packing(trip_id) if trip_id else None,
            "group": trips.groups.group(
                trip_id, user.user_id) if trip_id else None,
            **on_trip(trip_id, user),
            "plan": plan,
        }

    @app.get("/api/runs/{run_id}/stream")
    async def stream_run(
        run_id: Id,
        user: Me,
        after: Annotated[int, Query(ge=0)] = 0,
        last_event_id: Annotated[int, Header(ge=0)] = 0,
    ):
        """Live progress as server-sent events; also helps with the planning.

        `queue` events say how many plans wait `ahead` of this one, or null
        once it has started.

        `agent` events say which agent started or completed and when (`at`, in
        seconds since 1970), with its results and the `source` of its data.
        `end` carries the status the run reached; close the EventSource then,
        or it reconnects. Reconnecting is safe at any time: it replays missed
        events and resumes the run if its server went away. A browser only
        sends Last-Event-ID when it reconnects by itself, so a page that opens
        a new stream passes the last id it saw as `after`.
        """
        await run_in_threadpool(find_run, run_id, user)

        async def events():
            seen = max(after, last_event_id)
            started = last_sent = time.monotonic()
            told = None

            while time.monotonic() - started < MAX_STREAM_SECONDS:
                # Read the run before its events: once it has settled, no
                # event can appear that the second read would miss.
                run = await run_in_threadpool(service.store.get, run_id)
                new = await run_in_threadpool(
                    service.store.events, run_id, seen)

                for seen, event in new:
                    yield _sse("agent", event, seen)
                    last_sent = time.monotonic()

                if run.status != RUNNING:
                    yield _sse("end", json.dumps(
                        {"status": run.status, "error": run.error}))
                    return

                if run.lease_until < time.time():
                    await run_in_threadpool(service.start_next)
                    ahead = await run_in_threadpool(service.ahead_of, run_id)
                else:
                    ahead = None
                if ahead != told:
                    told = ahead
                    yield _sse("queue", json.dumps({"ahead": ahead}))

                if time.monotonic() - last_sent > PING_SECONDS:
                    # Keeps proxies from closing a quiet connection.
                    yield ": ping\n\n"
                    last_sent = time.monotonic()

                await asyncio.sleep(POLL_SECONDS)

        return StreamingResponse(
            events(), media_type="text/event-stream",
            headers={"Cache-Control": "no-cache, no-transform",
                     "X-Accel-Buffering": "no"},
        )

    @app.post("/api/runs/{run_id}/decision")
    def decide(run_id: Id, body: Decision, user: Me):
        """Approve the plan, or ask for changes and open the stream again."""
        approve = body.decision == "approve"
        if not approve and not body.comments:
            raise HTTPException(422, "Say what should change")

        plan = finished_plan(run_id, user)
        revision = plan.get("revision_count", 0)
        if not approve and revision >= MAX_REVISIONS:
            raise HTTPException(409, "This plan has no revisions left")

        if not approve:
            limits.spend(user.user_id, "change")
        if not service.store.decide(run_id, {
            "decision": "APPROVED" if approve else "REJECTED",
            "comments": body.comments,
            "revision": revision,
        }):
            if not approve:
                limits.refund(user.user_id, "change")
            raise HTTPException(409, "This plan has already been reviewed")

        requirements = plan.get("extracted_requirements") or {}
        add_trip_memory(requirements.get("destination"),
                        requirements.get("budget"), approve, body.comments,
                        user.user_id)

        if approve:
            # No agents left to run, so finish now instead of via the stream.
            worker = service.ensure_running(run_id)
            if worker:
                worker.join(timeout=30)
        else:
            jobs.wake()
        return {"run_id": run_id, "status": find_run(run_id, user).status}

    @app.post("/api/runs/{run_id}/retry")
    def retry(run_id: Id, user: Me):
        """Let a failed run continue; open the stream again afterwards."""
        find_run(run_id, user)
        # Free for the person, but the AI calls still count for everyone.
        limits.spend(user.user_id, "retry")
        if not service.store.retry(run_id):
            limits.refund(user.user_id, "retry")
            raise HTTPException(409, "Only a failed run can be retried")
        jobs.wake()
        return {"run_id": run_id, "status": RUNNING}

    @app.get("/api/runs/{run_id}/pdf")
    def run_pdf(run_id: Id, user: Me):
        return pdf(finished_plan(run_id, user))

    @app.get("/api/runs/{run_id}/calendar")
    def run_calendar(run_id: Id, user: Me):
        return calendar(finished_plan(run_id, user), run_id)

    @app.get("/api/runs/{run_id}/map")
    def run_map(run_id: Id, user: Me):
        """Places to show on a map. If `complete` is false, ask again."""
        return locate_plan(finished_plan(run_id, user))

    # ── Saved trips ───────────────────────────────────────────────────────

    def find_trip(trip_id):
        plan = trips.get_trip(trip_id)
        if plan is None:
            raise HTTPException(404, "Saved trip not found")
        # Anyone with the link can read this, so leave out what the owner
        # wrote when asking for changes.
        return {key: value for key, value in public_plan(plan).items()
                if key != "revision_history"}

    @app.post("/api/trips", status_code=201)
    def save_trip(body: NewTrip, user: Me):
        """Save a plan as a trip; saving the same plan again keeps one."""
        plan = finished_plan(body.run_id, user)
        return {"trip_id": trips.save_trip(user.user_id, plan, body.run_id)}

    @app.get("/api/trips")
    def list_trips(user: Me):
        """Their own saved trips, then the ones they joined."""
        return (trips.list_trips(user.user_id)
                + trips.groups.trips_of(user.user_id))

    @app.get("/api/trips/{trip_id}")
    def get_trip(trip_id: Id,
                 user: Annotated[User | None, Depends(current_user)]):
        """Anyone with the link can view a saved trip.

        What was booked, and for how much, is only for its owner, and so is
        the packing list. The group and the photos are only for the people
        in it.
        """
        plan = find_trip(trip_id)
        mine = user is not None and trips.owns(trip_id, user.user_id)
        return {
            "trip_id": trip_id,
            "plan": plan,
            "mine": mine,
            "bookings": trips.bookings(trip_id) if mine else {},
            "packing": trips.packing(trip_id) if mine else None,
            "group": user and trips.groups.group(trip_id, user.user_id),
            **on_trip(trip_id, user),
        }

    def own_trip(trip_id: Id, user: Me):
        if not trips.owns(trip_id, user.user_id):
            raise HTTPException(404, "Saved trip not found")
        return trip_id

    OwnTrip = Annotated[str, Depends(own_trip)]
    Kind = Literal["flight", "hotel"]

    @app.put("/api/trips/{trip_id}/bookings/{kind}")
    def book(trip_id: OwnTrip, kind: Kind, body: Booking):
        """Note what was booked elsewhere; answers with every booking."""
        trips.book(trip_id, kind, body.name, body.paid)
        return trips.bookings(trip_id)

    @app.delete("/api/trips/{trip_id}/bookings/{kind}")
    def unbook(trip_id: OwnTrip, kind: Kind):
        trips.unbook(trip_id, kind)
        return trips.bookings(trip_id)

    def change_trip(trip_id, change):
        try:
            plan = trips.change_plan(trip_id, change)
        except CantEdit as exc:
            raise HTTPException(422, str(exc)) from None
        if plan is None:
            raise HTTPException(409, "This trip is being changed elsewhere")
        return {"plan": find_trip(trip_id)}

    # Edits by hand. No agents run, so these don't count towards the limits.

    @app.put("/api/trips/{trip_id}/days/{number}")
    def change_day(trip_id: OwnTrip, number: int, body: DayPlan):
        """Replace one day, counting from 1; answers with the new plan."""
        return change_trip(
            trip_id, lambda plan: edit_day(plan, number, body))

    @app.put("/api/trips/{trip_id}/choice")
    def change_choice(trip_id: OwnTrip, body: Choice):
        """Count a different flight or hotel in the total."""
        return change_trip(trip_id, lambda plan: choose(plan, body))

    @app.put("/api/trips/{trip_id}/packing")
    def change_packing(trip_id: OwnTrip, body: PackingList):
        """Replace the whole packing list."""
        trips.pack(trip_id, body.model_dump()["items"])
        return {"packing": trips.packing(trip_id)}

    # ── Going together ────────────────────────────────────────────────────
    # Each of these answers with the whole group as it now is.

    def group_of(trip_id, user):
        return {"group": trips.groups.group(trip_id, user.user_id)}

    def in_group(trip_id: Id, user: Me):
        member_id = trips.groups.member_id(trip_id, user.user_id)
        if member_id is None:
            raise HTTPException(404, "Saved trip not found")
        return member_id

    Member = Annotated[str, Depends(in_group)]

    @app.post("/api/trips/{trip_id}/invite")
    def invite(trip_id: OwnTrip, body: NewInvite, user: Me):
        """Start the group, or replace its invite link with a new one."""
        if trips.groups.member_id(trip_id, user.user_id) is None:
            if not body.name:
                raise HTTPException(422, "Say what the group should call you")
            trips.groups.join(trip_id, user.user_id, body.name)
        trips.groups.new_invite(trip_id)
        return group_of(trip_id, user)

    @app.post("/api/trips/{trip_id}/members")
    def join(trip_id: Id, body: Joining, user: Me):
        code = trips.groups.invite_code(trip_id)
        if not code or not secrets.compare_digest(
                body.code.encode(), code.encode()):
            raise HTTPException(404, "This invite no longer works")
        try:
            trips.groups.join(trip_id, user.user_id, body.name)
        except GroupFull:
            raise HTTPException(409, "This group is full") from None
        return group_of(trip_id, user)

    @app.delete("/api/trips/{trip_id}/members/{member_id}")
    def leave(trip_id: Id, member_id: Id, me: Member, user: Me):
        """Leave the group; its owner can also take others out."""
        owner = trips.owns(trip_id, user.user_id)
        if owner == (member_id == me):
            # Not someone else's to remove, or the owner leaving.
            raise HTTPException(403, "You can't remove this person")
        trips.groups.remove(trip_id, member_id)
        if owner:
            # Or they could walk back in with the link they used.
            trips.groups.new_invite(trip_id)
        return group_of(trip_id, user)

    @app.put("/api/trips/{trip_id}/votes/{kind}")
    def vote(trip_id: Id, kind: Kind, body: Vote, me: Member, user: Me):
        """Vote for a flight or hotel. The owner still decides."""
        plan = find_trip(trip_id)
        if body.option is not None and (
                plan.get(f"{kind}_source") == "Dummy"
                or body.option >= len(plan.get(f"{kind}_options") or [])):
            raise HTTPException(422, f"There is no such {kind} to vote for")
        trips.groups.vote(trip_id, me, kind, body.option)
        return group_of(trip_id, user)

    @app.post("/api/trips/{trip_id}/expenses", status_code=201)
    def add_expense(trip_id: Id, body: Expense, me: Member, user: Me):
        """Note money someone paid. Nothing is charged or sent."""
        known = {m["id"] for m in group_of(trip_id, user)["group"]["members"]}
        if not {body.paid_by, *body.split_between} <= known:
            raise HTTPException(422, "Someone here isn't in the group")
        try:
            trips.groups.add_expense(trip_id, me, **body.model_dump())
        except GroupFull:
            raise HTTPException(409, "This group has no room for more") from None
        return group_of(trip_id, user)

    @app.delete("/api/trips/{trip_id}/expenses/{expense_id}")
    def delete_expense(trip_id: Id, expense_id: Id, me: Member, user: Me):
        """For whoever added it, and the trip's owner."""
        mine = trips.owns(trip_id, user.user_id)
        if not trips.groups.delete_expense(
                trip_id, expense_id, None if mine else me):
            raise HTTPException(404, "You can't delete this cost")
        return group_of(trip_id, user)

    # ── On the trip ───────────────────────────────────────────────────────

    def going(trip_id: Id, user: Me):
        if not trips.can_join_in(trip_id, user.user_id):
            raise HTTPException(404, "Saved trip not found")
        return trip_id

    GoingTo = Annotated[str, Depends(going)]

    @app.post("/api/trips/{trip_id}/photos", status_code=201)
    async def add_photo(trip_id: GoingTo, user: Me, request: Request):
        """Add a photo, sent as the plain body of the request."""
        data = b""
        async for chunk in request.stream():
            data += chunk
            if len(data) > MAX_UPLOAD:
                raise HTTPException(413, "This photo is too big")

        def add():
            trips.photos.check_room(trip_id)   # Before the work, and after.
            trips.photos.add(trip_id, user.user_id, shrink(data))
            return trips.photos.photos(trip_id, user.user_id)

        try:
            return {"photos": await run_in_threadpool(add)}
        except BadPhoto:
            raise HTTPException(422, "We can't read this photo") from None
        except NoRoom as exc:
            raise HTTPException(
                409 if exc.why == "trip" else 507, "No room for more photos",
            ) from None

    @app.get("/api/trips/{trip_id}/photos/{photo_id}")
    def photo(trip_id: GoingTo, photo_id: Id):
        try:
            data = trips.photos.read(trip_id, photo_id)
        except NoRoom:
            raise HTTPException(
                429, "Too many photos were looked at today") from None
        if data is None:
            raise HTTPException(404, "Photo not found")
        return Response(data, media_type="image/jpeg", headers={
            # A photo never changes, and reading one again isn't free.
            "Cache-Control": "private, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff"})

    @app.delete("/api/trips/{trip_id}/photos/{photo_id}")
    def delete_photo(trip_id: GoingTo, photo_id: Id, user: Me):
        """For whoever added it, and the trip's owner."""
        mine = trips.owns(trip_id, user.user_id)
        if not trips.photos.delete(
                trip_id, photo_id, None if mine else user.user_id):
            raise HTTPException(404, "You can't delete this photo")
        return {"photos": trips.photos.photos(trip_id, user.user_id)}

    @app.get("/api/push-key")
    def push_key(user: Me):
        """What a browser needs before it can receive reminders."""
        return {"key": public_key(trips.reminders.signing_key(new_key))}

    @app.put("/api/trips/{trip_id}/reminders")
    def remind(trip_id: GoingTo, body: Subscription, user: Me):
        """Send this browser reminders about the trip."""
        trips.reminders.turn_on(trip_id, user.user_id, body.endpoint,
                                body.keys.model_dump())
        return {"reminders": True}

    @app.delete("/api/trips/{trip_id}/reminders")
    def stop_reminding(trip_id: GoingTo, user: Me):
        trips.reminders.turn_off(trip_id, user.user_id)
        return {"reminders": False}

    @app.get("/api/trips/{trip_id}/calendar")
    def trip_calendar(trip_id: Id):
        return calendar(find_trip(trip_id), trip_id)

    @app.get("/api/trips/{trip_id}/pdf")
    def trip_pdf(trip_id: Id):
        return pdf(find_trip(trip_id))

    @app.get("/api/trips/{trip_id}/map")
    def trip_map(trip_id: Id):
        return locate_plan(find_trip(trip_id))

    @app.delete("/api/trips/{trip_id}", status_code=204)
    def delete_trip(trip_id: Id, user: Me):
        if not trips.delete_trip(trip_id, user.user_id):
            raise HTTPException(404, "Saved trip not found")

    # ── Running the site ──────────────────────────────────────────────────

    @app.get("/api/admin", dependencies=[Depends(only_admin)])
    def admin():
        """How the site is doing. Holds no names and no trips."""
        return overview(db, service, trips, limits, monitor)

    @app.put("/api/admin/planning", dependencies=[Depends(only_admin)])
    def stop_planning(body: Planning):
        """Stop new AI work for everyone, or allow it again."""
        limits.set_stopped(body.stopped)
        return {"stopped": body.stopped}

    def only_cron(request: Request):
        secret = os.getenv("CRON_SECRET") or ""
        sent = request.headers.get("authorization") or ""
        if not secret or not secrets.compare_digest(sent, f"Bearer {secret}"):
            raise HTTPException(401, "Not allowed")

    @app.post("/api/jobs/work", include_in_schema=False, status_code=204,
              dependencies=[Depends(only_cron)])
    def work():
        """The site calls this itself to keep the line of plans moving."""
        jobs.work()

    @app.get("/api/cron/reminders", include_in_schema=False,
             dependencies=[Depends(only_cron)])
    def reminders():
        """Vercel calls this each morning, India time."""
        counts = send_reminders(trips, google.public_url)
        logger.info("Reminders: %s", counts)
        return counts

    @app.get("/api/cron/cleanup", include_in_schema=False,
             dependencies=[Depends(only_cron)])
    def cleanup():
        """Delete old plans and expired data. Vercel calls this once a day."""
        old = service.store.older_than(KEEP_RUNS_DAYS * 86400, CLEANUP_BATCH)
        for run_id in old:
            service.forget(run_id)
        removed = {
            "plans": len(old),
            "sessions": accounts.prune(),
            "usage_days": limits.prune(),
            "cache": purge_cache(),
            "photo_days": trips.photos.prune(),
            "monitoring": monitor.prune(),
        }
        jobs.wake()   # In case a plan was left behind.
        logger.info("Cleanup removed %s", removed)
        return removed

    return app


def purge_cache():
    from tools.cache import cache

    return cache.purge_expired() or 0


def _default_app():
    if os.getenv("VERCEL") and not os.getenv("DATABASE_URL"):
        # Local files don't last on Vercel: every plan would be lost.
        raise RuntimeError("Set DATABASE_URL in the Vercel project's settings")

    from config.database import open_database
    from config.paths import RUNS_DB
    from graph.workflow import travel_graph
    from memory.trip_store import trip_store

    db = open_database(RUNS_DB)
    monitor = Monitor(db)
    logging.getLogger("travel").addHandler(monitor)
    call_listeners.append(monitor.ai_call)
    return create_app(
        RunService(db, travel_graph), trip_store, db, monitor=monitor)


app = _default_app()
