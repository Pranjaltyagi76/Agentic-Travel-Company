"""Runs the travel graph for the API, surviving cut-off requests.

Serverless hosts can stop or freeze a server mid-run, so no request owns a
run. A worker thread takes a short lease on it, advances the graph and logs
progress; the graph checkpoints every step. If the worker disappears, its
lease expires and the next request for the run starts a worker that continues
from the last checkpoint. Agents that had finished are not run again.

Only a few runs are worked on at once, since they share the AI providers'
limits per minute; the rest wait in line, oldest first (see backend/jobs.py).
"""

import os
import threading
import time
import uuid

from backend.run_store import (
    APPROVED,
    AWAITING_REVIEW,
    FAILED,
    RUNNING,
    LeaseLost,
    RunStore,
)
from config.logging_config import get_logger
from config.metrics import UsageTracker
from graph.runner import initial_state, run_config

logger = get_logger(__name__)

LEASE_SECONDS = 30
RENEW_SECONDS = 10

# How often one stretch of work may be cut off before the run counts as failed.
MAX_ATTEMPTS = 5

# Groq allows each model 8,000 tokens a minute and a plan uses about 16,000
# over both, so more at a time would mostly wait for each other.
PLANS_AT_ONCE = 2

# The parts of the graph state that users may see. Everything else stays on
# the server: destination_history and memory_summary quote other people's
# trips, and tool_logs can contain raw error text.
PLAN_KEYS = (
    "extracted_requirements",
    "budget_report",
    "flight_options", "best_flight", "flight_verified", "flight_source",
    "hotel_options", "best_hotel", "hotel_verified", "hotel_source",
    "visa_report",
    "weather_report",
    "deals_report",
    "itinerary",
    "supervisor_report", "trip_approved", "corrective_actions",
    "critic_report",
    "revision_history", "revision_count",
    # Only on saved trips that were changed by hand (backend/trip_edits.py).
    "chosen", "edited",
)

# The tool behind each research agent, as named in tool_logs.
AGENT_TOOLS = {
    "flight_agent": "Flight Tool",
    "hotel_agent": "Hotel Tool",
    "visa_agent": "Visa Tool",
    "weather_agent": "Weather Tool",
    "deals_agent": "Deals Tool",
    "itinerary_agent": "Itinerary Tool",
}
SOURCES = ("Tavily + LLM", "LLM", "Open-Meteo", "OpenWeather")

BUSY_MESSAGE = (
    "The AI service has reached its usage limit. Please try again later."
)
FAILED_MESSAGE = (
    "Something went wrong while planning this trip. Please try again."
)


def public_plan(state):
    return {key: state[key] for key in PLAN_KEYS if key in (state or {})}


def source_of(agent, result):
    """Where an agent's data came from; "none" if every source failed.

    Parallel agents can see each other's log entries, so look for its own.
    """
    for entry in reversed((result or {}).get("tool_logs") or []):
        if entry.get("tool") == AGENT_TOOLS.get(agent):
            source = entry.get("source")
            return source if entry.get("success") and source in SOURCES else "none"
    return None


def _error_message(exc):
    """What to tell the user. Exception text can hold keys, so never show it."""
    while exc:
        if getattr(exc, "status_code", None) == 429:
            return BUSY_MESSAGE
        exc = exc.__cause__ or exc.__context__
    return FAILED_MESSAGE


class RunService:

    def __init__(self, db, graph, at_once=None):
        self.store = RunStore(db)
        self._graph = graph
        self.at_once = at_once or int(
            os.getenv("PLANS_AT_ONCE") or PLANS_AT_ONCE)

    def plan(self, run_id):
        return public_plan(self._graph.get_state(run_config(run_id)).values)

    def forget(self, run_id):
        """Delete a run, its progress and its saved graph state."""
        delete = getattr(self._graph.checkpointer, "delete_thread", None)
        if delete:
            delete(run_id)
        self.store.delete(run_id)

    def start_next(self):
        """Start the runs first in line, if there is room for more."""
        now = time.time()
        line = self.store.unfinished()
        waiting = [run.run_id for run in line if run.lease_until < now]
        room = self.at_once - (len(line) - len(waiting))
        # Two servers may do this together: both pick the same runs, and a
        # lease goes to one of them.
        for run_id in waiting[:max(room, 0)]:
            self.ensure_running(run_id)

    def ahead_of(self, run_id):
        """How many runs wait before this one; None if it isn't waiting."""
        now = time.time()
        waiting = [run.run_id for run in self.store.unfinished()
                   if run.lease_until < now]
        return waiting.index(run_id) if run_id in waiting else None

    def ensure_running(self, run_id):
        """Start a worker, without waiting in line, unless one is on it.

        Returns its thread.
        """
        owner = uuid.uuid4().hex
        if not self.store.acquire(run_id, owner, LEASE_SECONDS, MAX_ATTEMPTS):
            self.store.give_up(run_id, FAILED_MESSAGE, MAX_ATTEMPTS)
            return None
        worker = _Worker(self.store, self._graph, run_id, owner)

        def work():
            worker.work()
            try:
                self.start_next()
            except Exception as exc:
                logger.warning("Could not start the next plan: %s", exc)

        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        return thread


class _Worker:

    def __init__(self, store, graph, run_id, owner):
        self._store = store
        self._graph = graph
        self._run_id = run_id
        self._owner = owner
        self._tracker = UsageTracker()
        self._previous_usage = {}
        self._lease_until = time.time() + LEASE_SECONDS
        self._stopped = threading.Event()

    def work(self):
        heartbeat = threading.Thread(target=self._keep_lease, daemon=True)
        try:
            run = self._store.get(self._run_id)
            self._previous_usage = run.usage
            self._seq = self._store.last_seq(self._run_id)
            heartbeat.start()
            try:
                status, error = self._advance(run), ""
            except LeaseLost:
                raise
            except Exception as exc:
                logger.exception("Run %s failed", self._run_id[:8])
                status, error = FAILED, _error_message(exc)
            self._store.settle(
                self._run_id, self._owner, status, self._usage(), error)
        except LeaseLost:
            logger.info("Run %s was taken over", self._run_id[:8])
        except Exception:
            # The lease expires by itself and the next request picks it up.
            logger.exception("Run %s was interrupted", self._run_id[:8])
        finally:
            self._stopped.set()

    def _advance(self, run):
        """Continue the graph to its next pause; returns the run's status."""
        config = {**run_config(self._run_id), "callbacks": [self._tracker]}
        snapshot = self._graph.get_state(config)
        state = snapshot.values
        graph_input = None

        if snapshot.created_at is None:
            graph_input = initial_state(
                run.query, run.user_id, run.details)
        elif not snapshot.next:
            return APPROVED
        elif "human_agent" in snapshot.next and not state.get("human_decision"):
            # Resuming a paused graph without a decision would approve it.
            # A decision for an earlier revision has already been applied.
            if run.decision.get("revision") != state.get("revision_count", 0):
                return AWAITING_REVIEW
            self._graph.update_state(config, {
                "human_decision": run.decision["decision"],
                "human_comments": run.decision["comments"],
            })

        # Agents of a half-finished parallel step whose results were saved.
        # LangGraph announces them again without rerunning them.
        saved = [t for t in snapshot.tasks if t.name not in snapshot.next]
        for task in saved:
            # It finished before the cut-off, but nobody noted when.
            self._log_agent(
                task.name, "completed", task.result, timed=False)
        skip = {task.id for task in saved}

        for mode, event in self._graph.stream(
            graph_input, config, stream_mode=["tasks", "custom"]
        ):
            self._check_lease()
            if mode == "custom":
                self._log_agent(event["agent"], event["status"], event["data"])
            elif event["name"] == "human_agent" or event["id"] in skip:
                continue
            elif "result" not in event:
                self._log_agent(event["name"], "started")
            elif not event["error"]:
                self._log_agent(event["name"], "completed", event["result"])

        snapshot = self._graph.get_state(config)
        return AWAITING_REVIEW if snapshot.next else APPROVED

    def _log_agent(self, agent, status, result=None, timed=True):
        event = {"agent": agent, "status": status}
        if timed:
            event["at"] = round(time.time(), 3)
        if status == "completed":
            result = dict(result or {})
            event["data"] = public_plan(result)
            source = source_of(agent, result)
            if source:
                event["source"] = source
        self._seq += 1
        self._store.add_event(self._run_id, self._seq, event)

    def _usage(self):
        now = self._tracker.snapshot()
        return {
            key: round(self._previous_usage.get(key, 0) + value, 6)
            for key, value in now.items()
        }

    def _check_lease(self):
        # A frozen server can wake up long after someone else took over.
        if time.time() > self._lease_until:
            self._renew()

    def _renew(self):
        renewed = time.time()
        self._store.renew(
            self._run_id, self._owner, LEASE_SECONDS, self._usage())
        self._lease_until = renewed + LEASE_SECONDS

    def _keep_lease(self):
        while not self._stopped.wait(RENEW_SECONDS):
            try:
                self._renew()
            except LeaseLost:
                return
            except Exception as exc:
                logger.warning("Could not renew lease: %s", exc)
