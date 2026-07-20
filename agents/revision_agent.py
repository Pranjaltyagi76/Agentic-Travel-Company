"""Graph-native revision node.

Runs inside the graph when the human rejects a plan: it interprets the review
comments, updates the requirements, re-runs only the affected research agents,
and routes back through the supervisor/critic for a fresh review (which then
pauses at the human step again). This replaces the old frontend-side
execute_revision path.

To avoid double-merging the shared reducer keys (activity_log, messages, ...),
it returns ONLY the domain outputs of the agents it re-runs.
"""

from agents.budget_agent import budget_agent
from agents.deals_agent import deals_agent
from agents.flight_agent import flight_agent
from agents.hotel_agent import hotel_agent
from agents.itinerary_agent import itinerary_agent
from agents.visa_agent import visa_agent
from agents.weather_agent import weather_agent

from agents.revision_interpreter import interpret_revision
from agents.revision_updater import update_requirements

from config.logging_config import get_logger

logger = get_logger(__name__)

# Cap revision cycles as a safety net (the loop is human-driven and pauses each
# cycle, but this guards against a routing misfire).
MAX_REVISIONS = 5


def _decide_reruns(revision):
    """Which research agents must re-run for this revision request.

    The itinerary and deals are derived from the same requirements as the rest,
    so they have to re-run whenever their inputs move. Leaving them stale gives
    the human a plan that prices one trip and describes another.
    """
    reruns = {
        "budget": False, "flight": False, "hotel": False,
        "visa": False, "weather": False, "itinerary": False, "deals": False,
    }

    if revision.get("days") is not None or revision.get("budget") is not None:
        reruns["budget"] = reruns["flight"] = reruns["hotel"] = True

    # Day count drives the per-day plan; budget drives which offers are useful.
    if revision.get("days") is not None:
        reruns["itinerary"] = True

    if revision.get("budget") is not None:
        reruns["deals"] = True

    # A new destination invalidates everything.
    if revision.get("destination"):
        for k in reruns:
            reruns[k] = True

    if revision.get("hotel_preference"):
        reruns["hotel"] = True

    if revision.get("transport_preference") or revision.get("travel_style"):
        reruns["budget"] = True
        # Travel style changes what the day plan should contain.
        if revision.get("travel_style"):
            reruns["itinerary"] = True

    if revision.get("reduce_budget"):
        reruns["budget"] = reruns["flight"] = reruns["hotel"] = True
        reruns["deals"] = True

    return reruns


def revision_agent(state):

    comments = state.get("human_comments", "") or ""
    requirements = state.get("extracted_requirements", {}) or {}

    revision_request = interpret_revision(comments)
    updated_requirements = update_requirements(requirements, revision_request)

    reruns = _decide_reruns(revision_request)

    logger.info(
        "Revision requested: %s | reruns=%s",
        revision_request,
        [k for k, v in reruns.items() if v],
    )

    # Working copy the re-run agents read from (updated requirements).
    work_state = dict(state)
    work_state["extracted_requirements"] = updated_requirements

    updates = {"extracted_requirements": updated_requirements}

    if reruns["budget"]:
        out = budget_agent(work_state)
        updates["budget_report"] = out.get("budget_report")

    if reruns["flight"]:
        out = flight_agent(work_state)
        for k in ("flight_options", "best_flight",
                  "flight_verified", "flight_source"):
            if k in out:
                updates[k] = out[k]

    if reruns["hotel"]:
        out = hotel_agent(work_state)
        for k in ("hotel_options", "best_hotel",
                  "hotel_verified", "hotel_source"):
            if k in out:
                updates[k] = out[k]

    if reruns["visa"]:
        updates["visa_report"] = visa_agent(work_state).get("visa_report")

    if reruns["weather"]:
        updates["weather_report"] = weather_agent(work_state).get("weather_report")

    if reruns["itinerary"]:
        updates["itinerary"] = itinerary_agent(work_state).get("itinerary")

    if reruns["deals"]:
        updates["deals_report"] = deals_agent(work_state).get("deals_report")

    # Record history, bump the guard, and clear the decision so the next
    # human review starts fresh.
    updates["revision_history"] = (
        state.get("revision_history", [])
        + [{"comments": comments, "request": revision_request}]
    )
    updates["revision_count"] = state.get("revision_count", 0) + 1
    updates["human_decision"] = ""
    updates["active_agent"] = "Revision Agent"

    return updates


def route_after_human(state):
    """After human review: revise on rejection, otherwise finish."""
    decision = (state.get("human_decision") or "").upper()

    if (
        decision == "REJECTED"
        and state.get("revision_count", 0) < MAX_REVISIONS
    ):
        return "revision_agent"

    return "__end__"
