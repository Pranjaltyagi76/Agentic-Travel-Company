"""Runner streaming helpers (isolated from the real graph)."""

from langgraph.checkpoint.memory import MemorySaver

import graph.runner as runner
from graph.workflow import graph


class _FakeGraph:
    def stream(self, state, config, stream_mode):
        assert stream_mode == "updates"
        yield {"memory_agent": {}}
        yield {"planner_agent": {}}
        yield {"flight_agent": {}, "hotel_agent": {}}   # a parallel superstep
        yield {"__interrupt__": ()}

    def get_state(self, config):
        return type("S", (), {"values": {"final_plan": "ready"}})()


def test_stream_planning_yields_each_node(monkeypatch):
    monkeypatch.setattr(runner, "travel_graph", _FakeGraph())
    seen = list(runner.stream_planning("q", "t1"))
    assert seen == [
        "memory_agent", "planner_agent",
        "flight_agent", "hotel_agent", "__interrupt__",
    ]


def test_get_run_state_returns_values(monkeypatch):
    monkeypatch.setattr(runner, "travel_graph", _FakeGraph())
    assert runner.get_run_state("t1") == {"final_plan": "ready"}


def test_revising_without_streaming(stub_agents, monkeypatch):
    """The evaluation script resumes with invoke(), where nothing reads the
    progress that the revision agent reports."""
    monkeypatch.setattr(runner, "travel_graph", graph.compile(
        checkpointer=MemorySaver(), interrupt_before=["human_agent"]))
    runner.start_planning("3 days in Goa", "t1")
    runner.submit_human_decision("t1", "REJECTED", "make it 2 days")
    assert runner.get_run_state("t1")["revision_count"] == 1
    assert runner.is_awaiting_human("t1")
