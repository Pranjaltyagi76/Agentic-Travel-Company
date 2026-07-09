"""Runner streaming helpers (isolated from the real graph)."""

import graph.runner as runner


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
