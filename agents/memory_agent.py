from memory.company_memory import (
    load_memory,
    get_destination_history
)
from memory.semantic_memory import (
    retrieve_similar
)

# NOTE: memory_agent runs BEFORE planner_agent, so extracted_requirements does
# not exist yet. We derive the destination straight from the raw user query
# with the planner's lightweight regex extractor, and use the full query text
# for semantic retrieval of relevant past trips (see [[semantic_memory]]).
from agents.planner_agent import (
    extract_requirements
)


def memory_agent(state):

    user_query = state.get("user_query", "")

    requirements = state.get(
        "extracted_requirements",
        {}
    )

    destination = requirements.get("destination")

    if not destination:
        destination = extract_requirements(user_query).get("destination")

    # Only this person's own past trips.
    user_id = state.get("user_id") or ""
    all_trips = load_memory(user_id)

    # Exact-destination history is kept for the planner's destination_history.
    history = (
        get_destination_history(destination, user_id)
        if destination
        else []
    )

    # Semantic retrieval: relevant past trips by TF-IDF similarity to the
    # request, even across different destinations (preference learning).
    query_text = user_query or (destination or "")
    similar = retrieve_similar(query_text, all_trips, top_k=3)

    context_trips = similar or history

    memory_summary = ""

    if context_trips:
        lines = []
        for trip in context_trips:
            lines.append(
                f"- {trip.get('destination')} "
                f"(budget {trip.get('budget')}, "
                f"approved={trip.get('approved')}): "
                f"{trip.get('comments', '')}"
            )
        memory_summary = (
            "Relevant past trips:\n" + "\n".join(lines)
        )

    budget_sensitive = any(
        not trip.get("approved", True)
        for trip in context_trips
    )

    return {
        "destination_history": history,
        "memory_summary": memory_summary,
        "budget_sensitive": budget_sensitive,
    }
