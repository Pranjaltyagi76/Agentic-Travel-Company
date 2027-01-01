"""Thin helpers around the checkpointed travel_graph for human-in-the-loop.

The graph is compiled with `interrupt_before=["human_agent"]`, so a run
executes every research/review agent, then PAUSES before the human step.
The API in
backend/ drives the graph itself; these helpers serve scripts such as
eval/run_eval.py:

    1. start_planning(...)          -> runs up to the pause, returns the plan
    2. look at the plan
    3. submit_human_decision(...)   -> resumes the graph to completion

State is persisted by the checkpointer (see memory/checkpoints.py), keyed by
thread_id, so a paused run outlives this process and can be resumed by another.
"""

from graph.workflow import (
    travel_graph
)


def run_config(thread_id):

    return {
        "configurable": {
            "thread_id": thread_id
        }
    }


def initial_state(user_query, user_id="", trip_details=None):

    # Minimal seed state. Reducer-backed / optional keys default inside agents.
    return {
        "messages": [],
        "user_query": user_query,
        "user_id": user_id,
        "trip_details": trip_details or {},
        "extracted_requirements": {},
        "company_tasks": [],
        "agent_messages": [],
        "activity_log": [],
        "budget_report": {},
        "flight_options": [],
        "hotel_options": [],
        "visa_report": {},
        "weather_report": {},
        "critic_feedback": [],
        "human_feedback": "",
        "final_plan": "",
        "active_agent": "",
        "completed_agents": [],
        "llm_calls": 0,
        "tool_logs": [],
        "events": []
    }


def start_planning(user_query, thread_id):
    """Run the pipeline up to the human review pause.

    Returns the graph state after the critic, ready to display. The run is
    now paused at the human_agent checkpoint under this thread_id.
    """

    return travel_graph.invoke(
        initial_state(user_query),
        run_config(thread_id)
    )


def stream_planning(user_query, thread_id):
    """Run the pipeline, yielding each node name as it completes.

    Lets the UI show live per-agent progress instead of one blocking call.
    Stops before the human review step (interrupt). Fetch the resulting state
    afterwards with get_run_state(thread_id).
    """

    for chunk in travel_graph.stream(
        initial_state(user_query),
        run_config(thread_id),
        stream_mode="updates"
    ):

        # In "updates" mode each chunk maps completed node name -> its update.
        # Parallel nodes may appear across chunks; yield every node seen.
        for node_name in chunk:

            yield node_name


def get_run_state(thread_id):
    """Return the full merged state for a (paused or finished) run."""

    return travel_graph.get_state(
        run_config(thread_id)
    ).values


def is_awaiting_human(thread_id):
    """True if a run is paused waiting for the human decision."""

    snapshot = travel_graph.get_state(
        run_config(thread_id)
    )

    return bool(snapshot.next) and (
        "human_agent" in snapshot.next
    )


def submit_human_decision(thread_id, decision, comments):
    """Write the human decision into the paused state and resume to END.

    Returns the final graph state (includes human_agent output such as
    revision_tasks). Safe no-op-ish if the thread isn't paused.
    """

    config = run_config(thread_id)

    # Merge the human's input into the checkpointed state...
    travel_graph.update_state(
        config,
        {
            "human_decision": decision,
            "human_comments": comments
        }
    )

    # ...then resume from the checkpoint (None input = continue).
    return travel_graph.invoke(
        None,
        config
    )
