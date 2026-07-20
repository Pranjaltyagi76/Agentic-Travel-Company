from langgraph.graph import (
    StateGraph,
    START,
    END
)
import sqlite3

from langgraph.checkpoint.sqlite import (
    SqliteSaver
)
from config.paths import (
    CHECKPOINTS_DB
)
from agents.hotel_agent import (
    hotel_agent
)
from state.company_state import (
    CompanyState
)

from agents.planner_agent import (
    planner_agent
)
from agents.budget_agent import (
    budget_agent
)
from agents.flight_agent import (
    flight_agent
)
from agents.visa_agent import (
    visa_agent
)

from agents.weather_agent import (
    weather_agent
)
from agents.deals_agent import (
    deals_agent
)
from agents.itinerary_agent import (
    itinerary_agent
)
from agents.supervisor_agent import (
    supervisor_agent
)
from agents.critic_agent import (
    critic_agent
)
from agents.human_agent import (
    human_agent
)
from agents.memory_agent import (
    memory_agent
)
from agents.revision_agent import (
    revision_agent,
    route_after_human
)

graph = StateGraph(
    CompanyState
)
graph.add_node(
    "human_agent",
    human_agent
)

graph.add_node(
    "planner_agent",
    planner_agent
)

graph.add_node(
    "memory_agent",
    memory_agent
)

graph.add_node(
    "budget_agent",
    budget_agent
)

graph.add_node(
    "flight_agent",
    flight_agent
)
graph.add_node(
    "hotel_agent",
    hotel_agent
)
graph.add_node(
    "visa_agent",
    visa_agent
)

graph.add_node(
    "weather_agent",
    weather_agent
)
graph.add_node(
    "deals_agent",
    deals_agent
)
graph.add_node(
    "itinerary_agent",
    itinerary_agent
)
graph.add_node(
    "supervisor_agent",
    supervisor_agent
)
graph.add_node(
    "critic_agent",
    critic_agent
)
graph.add_node(
    "revision_agent",
    revision_agent
)

graph.add_edge(
    START,
    "memory_agent"
)

graph.add_edge(
    "memory_agent",
    "planner_agent"
)

# ── Parallel research fan-out ─────────────────────────────────────────────
# All seven compute agents depend only on the planner's requirements, so they
# run concurrently in one superstep instead of a slow serial chain. Shared
# state keys (activity_log, events, company_tasks, ...) use merge reducers in
# CompanyState so these parallel writes don't collide.
RESEARCH_AGENTS = [
    "budget_agent",
    "flight_agent",
    "hotel_agent",
    "visa_agent",
    "weather_agent",
    "deals_agent",
    "itinerary_agent"
]

for _agent in RESEARCH_AGENTS:

    # fan-out: planner -> each research agent
    graph.add_edge(
        "planner_agent",
        _agent
    )

    # join: each research agent -> supervisor (supervisor waits for all)
    graph.add_edge(
        _agent,
        "supervisor_agent"
    )

graph.add_edge(
    "supervisor_agent",
    "critic_agent"
)

graph.add_edge(
    "critic_agent",
    "human_agent"
)

# Graph-native human-in-the-loop revision:
#   approve -> END
#   reject  -> revision_agent -> supervisor -> critic -> (pause at human again)
graph.add_conditional_edges(
    "human_agent",
    route_after_human,
    {
        "revision_agent": "revision_agent",
        "__end__": END
    }
)

graph.add_edge(
    "revision_agent",
    "supervisor_agent"
)

# SQLite checkpointer: durably persists run state (keyed by thread_id) to a
# local file, so an interrupted human-in-the-loop run survives an app restart
# and can still be resumed. check_same_thread=False + WAL let the parallel
# research agents (which run in worker threads) share the connection safely.
_checkpoint_conn = sqlite3.connect(
    CHECKPOINTS_DB,
    check_same_thread=False
)
_checkpoint_conn.execute(
    "PRAGMA journal_mode=WAL"
)

checkpointer = SqliteSaver(
    _checkpoint_conn
)
checkpointer.setup()

# Pause the run before the human review step so a real person can approve or
# request revisions. Resume by invoking again with the same thread_id after
# writing human_decision / human_comments into the state.
travel_graph = graph.compile(
    checkpointer=checkpointer,
    interrupt_before=[
        "human_agent"
    ]
)