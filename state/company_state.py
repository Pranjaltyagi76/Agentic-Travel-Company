from typing import TypedDict
from typing import Annotated
import operator

from langchain_core.messages import AnyMessage


# ── Reducers ──────────────────────────────────────────────────────────────
# When research agents run in parallel (fan-out from the planner) they all
# write these shared keys in the same LangGraph superstep. A plain key would
# raise InvalidUpdateError ("can receive only one value per step"), so each
# shared list uses a merge reducer. The reducers are idempotent: agents can
# keep returning the FULL accumulated list (as they do today) and merging
# stays correct for both sequential and parallel execution.

def merge_unique(existing, update):
    """Union two lists preserving order, dropping duplicates."""
    result = list(existing or [])
    for item in (update or []):
        if item not in result:
            result.append(item)
    return result


def merge_tasks(existing, update):
    """Merge task dicts by task_id; a Completed status never downgrades."""
    merged = {}
    order = []
    for task in list(existing or []):
        tid = task.get("task_id")
        merged[tid] = dict(task)
        order.append(tid)
    for task in (update or []):
        tid = task.get("task_id")
        if tid not in merged:
            merged[tid] = dict(task)
            order.append(tid)
        elif task.get("status") == "Completed":
            merged[tid]["status"] = "Completed"
    return [merged[tid] for tid in order]


def take_last(existing, update):
    """Last non-null write wins (for scalar keys like active_agent)."""
    return update if update is not None else existing


class CompanyState(TypedDict):

    messages: Annotated[
        list[AnyMessage],
        operator.add
    ]
    tool_logs: Annotated[list, merge_unique]

    user_query: str

    # Whose trip this is: memory recall uses only their own past trips.
    user_id: str

    # Dates, travellers and passport picked in the form, as requirements.
    trip_details: dict

    extracted_requirements: dict

    company_tasks: Annotated[list, merge_tasks]

    agent_messages: Annotated[list, merge_unique]

    activity_log: Annotated[list, merge_unique]

    budget_report: dict

    flight_options: list
    best_flight: dict
    hotel_options: list
    best_hotel: dict

    # Data-quality signals: True only when sourced from real inventory
    # Written by exactly one agent each, so no reducer needed.
    flight_verified: bool
    flight_source: str
    hotel_verified: bool
    hotel_source: str

    visa_report: dict

    weather_report: dict

    critic_feedback: list

    human_feedback: str

    final_plan: str

    supervisor_report: dict

    trip_approved: bool

    corrective_actions: list

    revision_required: bool

    revision_tasks: list

    revised_budget: bool

    revised_flight: bool

    revised_hotel: bool

    human_comments: str

    human_decision: str

    critic_report: dict

    critic_score: int

    critic_verdict: str

    active_agent: Annotated[str, take_last]

    completed_agents: Annotated[list, merge_unique]

    llm_calls: int

    events: Annotated[list, merge_unique]

    destination_history: list
    
    memory_summary: str
 
    budget_sensitive: bool

    revision_complete: bool

    revision_history: list

    revision_count: int

    rerun_budget: bool

    rerun_flight: bool

    rerun_hotel: bool

    rerun_visa: bool

    rerun_weather: bool

    deals_report: dict

    itinerary: dict

    selected_places: list