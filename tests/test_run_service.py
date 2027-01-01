"""Runs must survive cut-off servers without repeating or losing work."""

import json
import threading
import time

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

import backend.run_service as rs
from agents.revision_agent import route_after_human
from backend.run_service import RunService
from backend.run_store import APPROVED, AWAITING_REVIEW, FAILED, RUNNING
from state.company_state import CompanyState


class FakeTravel:
    """The real graph's shape with instant agents that can misbehave."""

    def __init__(self):
        self.calls = []
        self.hooks = {}
        self.saver = MemorySaver()

        builder = StateGraph(CompanyState)
        outputs = {
            "planner_agent": lambda s: {
                "extracted_requirements": {"destination": s["user_query"]},
                "memory_summary": "PRIVATE: someone else's trip"},
            "flight_agent": lambda s: {"flight_options": [{"airline": "A"}]},
            "hotel_agent": lambda s: {"hotel_options": [{"hotel_name": "H"}]},
            "critic_agent": lambda s: {"critic_report": {"score": 1}},
            "human_agent": lambda s: {"revision_tasks": []},
            "revision_agent": lambda s: {
                "revision_count": s.get("revision_count", 0) + 1,
                "human_decision": ""},
        }
        for name, output in outputs.items():
            builder.add_node(name, self._node(name, output))
        builder.add_edge(START, "planner_agent")
        for research in ("flight_agent", "hotel_agent"):
            builder.add_edge("planner_agent", research)
        builder.add_edge(["flight_agent", "hotel_agent"], "critic_agent")
        builder.add_edge("critic_agent", "human_agent")
        builder.add_conditional_edges(
            "human_agent", route_after_human,
            {"revision_agent": "revision_agent", "__end__": END})
        builder.add_edge("revision_agent", "critic_agent")
        self.graph = builder.compile(
            checkpointer=self.saver, interrupt_before=["human_agent"])

    def _node(self, name, output):
        def run(state):
            self.calls.append(name)
            self.hooks.get(name, lambda: None)()
            return output(state)
        return run


@pytest.fixture
def travel():
    return FakeTravel()


@pytest.fixture
def service(db, travel):
    return RunService(db, travel.graph)


def advance(service, run_id):
    """Work on the run until it settles; returns it."""
    worker = service.ensure_running(run_id)
    if worker:
        worker.join(timeout=30)
        assert not worker.is_alive()
    return service.store.get(run_id)


def expire_lease(db):
    db.execute("UPDATE runs SET lease_until = 0")


def decide(service, run_id, decision, revision=0):
    return service.store.decide(run_id, {
        "decision": decision, "comments": "c", "revision": revision})


def test_plan_revise_approve(service, travel):
    run_id = service.store.create("Goa")
    assert advance(service, run_id).status == AWAITING_REVIEW

    assert decide(service, run_id, "REJECTED")
    assert advance(service, run_id).status == AWAITING_REVIEW
    assert service.plan(run_id)["revision_count"] == 1

    assert decide(service, run_id, "APPROVED", revision=1)
    assert advance(service, run_id).status == APPROVED
    assert travel.calls.count("planner_agent") == 1
    assert travel.calls.count("revision_agent") == 1


def test_failed_run_continues_without_repeating_finished_agents(
    service, travel
):

    def fail_once():
        # Fail only after the parallel flight search has been saved.
        # Look for its result: the empty starting state has the key too.
        for _ in range(500):
            if any("airline" in str(w)
                   for w in list(travel.saver.writes.values())):
                break
            time.sleep(0.01)
        travel.hooks.clear()
        raise RuntimeError("secret gsk_123")

    travel.hooks["hotel_agent"] = fail_once
    run_id = service.store.create("Goa")
    run = advance(service, run_id)
    assert run.status == FAILED
    assert run.error == rs.FAILED_MESSAGE

    assert advance(service, run_id).status == FAILED   # not retried by itself
    assert service.store.retry(run_id)
    assert advance(service, run_id).status == AWAITING_REVIEW
    assert travel.calls.count("planner_agent") == 1
    assert travel.calls.count("flight_agent") == 1
    assert travel.calls.count("hotel_agent") == 2

    events = [event for _, event in service.store.events(run_id)]
    # Every agent ends up completed, none left looking busy.
    for agent in ("planner_agent", "flight_agent", "hotel_agent",
                  "critic_agent"):
        last = [e for e in events if f'"{agent}"' in e][-1]
        assert '"completed"' in last


def test_only_one_worker_at_a_time(service, travel):
    release = threading.Event()
    travel.hooks["planner_agent"] = lambda: release.wait(20)
    run_id = service.store.create("Goa")
    first = service.ensure_running(run_id)
    assert service.ensure_running(run_id) is None
    release.set()
    first.join(timeout=30)
    assert travel.calls.count("planner_agent") == 1


def test_frozen_server_stops_when_it_wakes_up(service, travel, db):
    """It must not overwrite the run of the server that took over."""
    asleep, wake = threading.Event(), threading.Event()

    def freeze():
        travel.hooks.clear()
        asleep.set()
        wake.wait(20)

    travel.hooks["critic_agent"] = freeze
    run_id = service.store.create("Goa")
    frozen = rs._Worker(
        service.store, travel.graph, run_id, "frozen")
    assert service.store.acquire(run_id, "frozen", 30, 5)
    thread = threading.Thread(target=frozen.work)
    thread.start()
    assert asleep.wait(20)

    expire_lease(db)
    assert advance(service, run_id).status == AWAITING_REVIEW
    events = service.store.events(run_id)

    frozen._lease_until = 0     # the time it slept through
    wake.set()
    thread.join(timeout=30)
    assert service.store.events(run_id) == events
    assert service.store.get(run_id).status == AWAITING_REVIEW


def test_long_agent_keeps_its_lease(service, travel, monkeypatch):
    monkeypatch.setattr(rs, "LEASE_SECONDS", 1.5)
    monkeypatch.setattr(rs, "RENEW_SECONDS", 0.2)
    release = threading.Event()
    travel.hooks["planner_agent"] = lambda: release.wait(20)
    run_id = service.store.create("Goa")
    worker = service.ensure_running(run_id)
    time.sleep(2.5)
    assert service.ensure_running(run_id) is None
    release.set()
    worker.join(timeout=30)
    assert service.store.get(run_id).status == AWAITING_REVIEW


def test_cut_off_just_before_settling(service, travel, db):
    """The graph paused, but the server died before saying so."""
    run_id = service.store.create("Goa")
    advance(service, run_id)
    db.execute("UPDATE runs SET status = ?", (RUNNING,))
    # Resuming a paused graph would approve the plan nobody has seen.
    assert advance(service, run_id).status == AWAITING_REVIEW

    decide(service, run_id, "REJECTED")
    advance(service, run_id)
    db.execute("UPDATE runs SET status = ?", (RUNNING,))
    # The same request must not be applied a second time either.
    assert advance(service, run_id).status == AWAITING_REVIEW
    assert travel.calls.count("revision_agent") == 1


def test_cut_off_during_a_revision(service, travel, db):
    run_id = service.store.create("Goa")
    advance(service, run_id)

    def die():
        travel.hooks.clear()
        raise RuntimeError("cut off")

    travel.hooks["revision_agent"] = die
    decide(service, run_id, "REJECTED")
    advance(service, run_id)
    db.execute("UPDATE runs SET status = ?", (RUNNING,))
    assert advance(service, run_id).status == AWAITING_REVIEW
    assert service.plan(run_id)["revision_count"] == 1


def test_run_that_is_always_cut_off_eventually_fails(service, db):
    run_id = service.store.create("Goa")
    for attempt in range(rs.MAX_ATTEMPTS):
        assert service.store.acquire(
            run_id, f"dead{attempt}", 30, rs.MAX_ATTEMPTS)
        expire_lease(db)
    assert service.ensure_running(run_id) is None
    assert service.store.get(run_id).status == FAILED
    assert service.store.retry(run_id)
    assert advance(service, run_id).status == AWAITING_REVIEW


def test_a_decision_counts_once(service):
    run_id = service.store.create("Goa")
    assert not decide(service, run_id, "APPROVED")      # nothing to review yet
    advance(service, run_id)
    assert decide(service, run_id, "APPROVED")
    assert not decide(service, run_id, "REJECTED")


def test_rate_limit_is_explained(service, travel):
    class RateLimited(Exception):
        status_code = 429

    def limited():
        try:
            raise RateLimited("key gsk_123")
        except RateLimited as exc:
            raise RuntimeError("wrapped") from exc

    travel.hooks["planner_agent"] = limited
    run_id = service.store.create("Goa")
    assert advance(service, run_id).error == rs.BUSY_MESSAGE


def test_users_never_see_internal_state(service, travel):
    run_id = service.store.create("Goa")
    advance(service, run_id)
    assert "PRIVATE" in str(travel.graph.get_state(
        {"configurable": {"thread_id": run_id}}).values)
    assert "PRIVATE" not in str(service.plan(run_id))
    assert "PRIVATE" not in str(service.store.events(run_id))


def test_usage_is_counted_per_run(service, travel):
    from langchain_core.language_models.fake_chat_models import (
        FakeListChatModel)

    model = FakeListChatModel(responses=["x"]).with_fallbacks(
        [FakeListChatModel(responses=["y"])])
    both_started = threading.Barrier(2)

    def call():
        both_started.wait(20)
        model.invoke("hi")

    travel.hooks["planner_agent"] = call
    runs = [service.store.create(q) for q in ("Goa", "Bali")]
    workers = [service.ensure_running(r) for r in runs]
    for worker in workers:
        worker.join(timeout=30)
    assert [service.store.get(r).usage["llm_calls"] for r in runs] == [1, 1]

    # A revision adds to the run's total.
    travel.hooks = {"revision_agent": lambda: model.invoke("hi")}
    decide(service, runs[0], "REJECTED")
    assert advance(service, runs[0]).usage["llm_calls"] == 2


def test_events_say_when_and_from_where(service, travel):
    before = time.time()
    run_id = service.store.create("Goa")
    advance(service, run_id)
    events = [json.loads(e) for _, e in service.store.events(run_id)]
    times = [event["at"] for event in events]
    assert times == sorted(times)
    assert before - 1 <= times[0] <= time.time()


def test_source_of_an_agents_data():
    logs = [
        {"tool": "Flight Tool", "source": "LLM", "success": True},
        {"tool": "Flight Tool", "source": "Tavily + LLM", "success": True},
        # Written by an agent running beside it.
        {"tool": "Hotel Tool", "source": "Dummy", "success": False},
    ]
    assert rs.source_of("flight_agent", {"tool_logs": logs}) == "Tavily + LLM"
    assert rs.source_of("hotel_agent", {"tool_logs": logs}) == "none"
    assert rs.source_of("visa_agent", {"tool_logs": logs}) is None
    assert rs.source_of("budget_agent", {"tool_logs": logs}) is None
    # Only names we know reach the user, never text from an error.
    odd = [{"tool": "Visa Tool", "source": "key gsk_123", "success": True}]
    assert rs.source_of("visa_agent", {"tool_logs": odd}) == "none"
