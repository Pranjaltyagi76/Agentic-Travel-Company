"""HTTP API for the travel company.

    uvicorn backend.main:app --no-access-log

A trip goes: POST /api/runs, then GET /api/runs/{id}/stream until its `end`
event, then POST /api/runs/{id}/decision. After asking for a revision, open
the stream again.

There are no accounts yet. As in memory/trip_store.py, ids are full random
uuid4 hex and act as the credential, so don't log them.
"""

import asyncio
import json
import time
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Path, Query, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, BeforeValidator, StringConstraints

from agents.revision_agent import MAX_REVISIONS
from backend.places import locate_plan
from backend.run_service import RunService, public_plan
from backend.run_store import APPROVED, AWAITING_REVIEW, RUNNING
from config.logging_config import get_logger
from memory.company_memory import add_trip_memory

logger = get_logger(__name__)

POLL_SECONDS = 0.5
PING_SECONDS = 15

# End the stream before Vercel's 300-second limit does. The browser reconnects
# by itself and continues after the last event it saw.
MAX_STREAM_SECONDS = 240

Id = Annotated[str, Path(pattern="^[0-9a-f]{32}$")]
AccountId = Annotated[
    str, Header(alias="X-Account-Id", pattern="^[0-9a-f]{32}$")]


# Postgres text can't hold NUL characters.
_drop_nul = BeforeValidator(
    lambda v: v.replace("\0", "") if isinstance(v, str) else v)


class NewRun(BaseModel):
    query: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=3, max_length=1000), _drop_nul]


class Decision(BaseModel):
    decision: Literal["approve", "revise"]
    comments: Annotated[str, StringConstraints(
        strip_whitespace=True, max_length=1000), _drop_nul] = ""


class NewTrip(BaseModel):
    run_id: Annotated[str, StringConstraints(pattern="^[0-9a-f]{32}$")]


def _sse(event, data, event_id=None):
    prefix = f"id: {event_id}\n" if event_id else ""
    return f"{prefix}event: {event}\ndata: {data}\n\n"


def create_app(service, trips, db):

    app = FastAPI(
        title="AI Travel Company API",
        docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json",
    )

    @app.exception_handler(RequestValidationError)
    def invalid_request(request, exc):
        # The default reply repeats the input, which fails if it isn't text.
        problem = exc.errors()[0]
        return JSONResponse(
            {"detail": f"{problem['loc'][-1]}: {problem['msg']}"}, 422)

    def find_run(run_id):
        run = service.store.get(run_id)
        if run is None:
            raise HTTPException(404, "Trip plan not found")
        return run

    def finished_plan(run_id):
        if find_run(run_id).status not in (AWAITING_REVIEW, APPROVED):
            raise HTTPException(409, "This trip plan isn't ready yet")
        return service.plan(run_id)

    def pdf(plan):
        # Imported here because it is slow to load and rarely needed.
        from ui.pdf_export import build_travel_pdf, pdf_filename

        return Response(
            build_travel_pdf(plan), media_type="application/pdf",
            headers={"Content-Disposition":
                     f'attachment; filename="{pdf_filename(plan)}"'},
        )

    @app.get("/api/health")
    def health():
        try:
            db.query("SELECT 1")
        except Exception as exc:
            logger.error("Database unavailable: %s", exc)
            return JSONResponse({"status": "database unavailable"}, 503)
        return {"status": "ok"}

    # ── Planning ──────────────────────────────────────────────────────────

    @app.post("/api/runs", status_code=201)
    def create_run(body: NewRun):
        """Record a trip request. Opening its stream starts the agents."""
        return {"run_id": service.store.create(body.query), "status": RUNNING}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: Id):
        run = find_run(run_id)
        plan = service.plan(run_id)
        return {
            "run_id": run_id,
            "query": run.query,
            "status": run.status,
            "error": run.error,
            "usage": run.usage,
            "revisions_left": MAX_REVISIONS - plan.get("revision_count", 0),
            "plan": plan,
        }

    @app.get("/api/runs/{run_id}/stream")
    async def stream_run(
        run_id: Id,
        after: Annotated[int, Query(ge=0)] = 0,
        last_event_id: Annotated[int, Header(ge=0)] = 0,
    ):
        """Live progress as server-sent events; also does the planning.

        `agent` events say which agent started or completed, with its results.
        `end` carries the status the run reached; close the EventSource then,
        or it reconnects. Reconnecting is safe at any time: it replays missed
        events and resumes the run if its server went away. A browser only
        sends Last-Event-ID when it reconnects by itself, so a page that opens
        a new stream passes the last id it saw as `after`.
        """
        await run_in_threadpool(find_run, run_id)

        async def events():
            seen = max(after, last_event_id)
            started = last_sent = time.monotonic()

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
                    await run_in_threadpool(service.ensure_running, run_id)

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
    def decide(run_id: Id, body: Decision):
        """Approve the plan, or ask for changes and open the stream again."""
        approve = body.decision == "approve"
        if not approve and not body.comments:
            raise HTTPException(422, "Say what should change")

        plan = finished_plan(run_id)
        revision = plan.get("revision_count", 0)
        if not approve and revision >= MAX_REVISIONS:
            raise HTTPException(409, "This plan has no revisions left")

        if not service.store.decide(run_id, {
            "decision": "APPROVED" if approve else "REJECTED",
            "comments": body.comments,
            "revision": revision,
        }):
            raise HTTPException(409, "This plan has already been reviewed")

        requirements = plan.get("extracted_requirements") or {}
        add_trip_memory(requirements.get("destination"),
                        requirements.get("budget"), approve, body.comments)

        if approve:
            # No agents left to run, so finish now instead of via the stream.
            worker = service.ensure_running(run_id)
            if worker:
                worker.join(timeout=30)
        return {"run_id": run_id, "status": find_run(run_id).status}

    @app.post("/api/runs/{run_id}/retry")
    def retry(run_id: Id):
        """Let a failed run continue; open the stream again afterwards."""
        find_run(run_id)
        if not service.store.retry(run_id):
            raise HTTPException(409, "Only a failed run can be retried")
        return {"run_id": run_id, "status": RUNNING}

    @app.get("/api/runs/{run_id}/pdf")
    def run_pdf(run_id: Id):
        return pdf(finished_plan(run_id))

    @app.get("/api/runs/{run_id}/map")
    def run_map(run_id: Id):
        """Places to show on a map. If `complete` is false, ask again."""
        return locate_plan(finished_plan(run_id))

    # ── Saved trips ───────────────────────────────────────────────────────

    def find_trip(trip_id):
        plan = trips.get_trip(trip_id)
        if plan is None:
            raise HTTPException(404, "Saved trip not found")
        return public_plan(plan)

    @app.post("/api/trips", status_code=201)
    def save_trip(body: NewTrip, account_id: AccountId):
        plan = finished_plan(body.run_id)
        return {"trip_id": trips.save_trip(account_id, plan)}

    @app.get("/api/trips")
    def list_trips(account_id: AccountId):
        return trips.list_trips(account_id)

    @app.get("/api/trips/{trip_id}")
    def get_trip(trip_id: Id):
        """Anyone with the link can view a saved trip."""
        return {"trip_id": trip_id, "plan": find_trip(trip_id)}

    @app.get("/api/trips/{trip_id}/pdf")
    def trip_pdf(trip_id: Id):
        return pdf(find_trip(trip_id))

    @app.get("/api/trips/{trip_id}/map")
    def trip_map(trip_id: Id):
        return locate_plan(find_trip(trip_id))

    @app.delete("/api/trips/{trip_id}", status_code=204)
    def delete_trip(trip_id: Id, account_id: AccountId):
        if not trips.delete_trip(trip_id, account_id):
            raise HTTPException(404, "Saved trip not found")

    return app


def _default_app():
    from config.database import open_database
    from config.paths import RUNS_DB
    from graph.workflow import travel_graph
    from memory.trip_store import trip_store

    db = open_database(RUNS_DB)
    return create_app(RunService(db, travel_graph), trip_store, db)


app = _default_app()
