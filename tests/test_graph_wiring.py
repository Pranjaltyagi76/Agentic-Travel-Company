"""Graph topology: parallel fan-out/join, checkpointer, interrupt, reducers."""

import typing

from graph.workflow import travel_graph
from state.company_state import (
    CompanyState,
    merge_unique,
    merge_tasks,
    take_last,
)


RESEARCH = {
    "budget_agent", "flight_agent", "hotel_agent", "visa_agent",
    "weather_agent", "deals_agent", "itinerary_agent",
}


def _edges():
    return [(e.source, e.target) for e in travel_graph.get_graph().edges]


def test_planner_fans_out_to_all_research_agents():
    targets = {t for s, t in _edges() if s == "planner_agent"}
    assert RESEARCH.issubset(targets)


def test_research_agents_join_at_supervisor():
    sources = {s for s, t in _edges() if t == "supervisor_agent"}
    assert RESEARCH.issubset(sources)


def test_checkpointer_and_human_interrupt():
    assert travel_graph.checkpointer is not None
    assert "human_agent" in travel_graph.interrupt_before_nodes


def test_shared_keys_have_reducers():
    hints = typing.get_type_hints(CompanyState, include_extras=True)
    for key, reducer in [
        ("activity_log", merge_unique),
        ("agent_messages", merge_unique),
        ("events", merge_unique),
        ("completed_agents", merge_unique),
        ("tool_logs", merge_unique),
        ("company_tasks", merge_tasks),
        ("active_agent", take_last),
    ]:
        meta = getattr(hints[key], "__metadata__", ())
        assert reducer in meta, f"{key} missing reducer {reducer.__name__}"
