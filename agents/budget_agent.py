from langchain_core.messages import AIMessage

from memory.activity_logger import (
    log_activity
)
from config.llm import (
    llm
)

from config.json_parser import (
    invoke_llm_json
)

from tools.validation import (
    coerce_price,
    return_fare
)

from memory.message_board import (
    send_agent_message
)

from memory.stream_events import (
    create_event
)


def estimate_trip_cost_rule(

    requirements

):

    days = requirements.get(
        "days"
    ) or 3

    estimated_cost = (
        days * 6000
    )

    return estimated_cost

DEFAULT_SUGGESTIONS = [
    "Choose a cheaper hotel",
    "Book economy flights"
]


def estimate_trip_cost_llm(
    requirements
):
    """Estimate cost and, in the same call, ways to reduce it.

    Returns a dict with a positive integer "estimated_trip_cost", or None.
    """

    prompt = f"""
You are an expert travel budget planner.

Estimate the total trip cost in Indian Rupees (INR) for ALL travelers.

Consider
- origin and destination
- days
- number of travelers
- travel style
- hotel preference
- transportation

Also suggest up to three practical ways to reduce the cost of this trip.

Return ONLY JSON.

Example

{{
    "estimated_trip_cost": 42000,
    "reason": "Flights and hotels are moderately expensive.",
    "suggestions": [
        "Choose a cheaper hotel",
        "Book economy flights"
    ]
}}

Requirements

{requirements}
"""

    result = invoke_llm_json(llm, prompt)

    if not isinstance(result, dict):
        return None

    cost = coerce_price(result.get("estimated_trip_cost"))

    if cost <= 0:
        return None

    return {**result, "estimated_trip_cost": cost}


def budget_agent(
    state
):

    requirements = state.get(
        "extracted_requirements",
        {}
    )
    budget_sensitive = state.get(
        "budget_sensitive",
        False
    )

    company_tasks = state.get(
        "company_tasks",
        []
    )

    updated_tasks = []

    for task in company_tasks:

        # task["status"] = (
        #     "Completed"
        # )

        updated_tasks.append(
            task
        )

    user_budget = requirements.get(
        "budget"
    )

    llm_budget = estimate_trip_cost_llm(

        requirements

    )

    if llm_budget:

        estimated_cost = (

            llm_budget.get(

                "estimated_trip_cost",

                0

            )

        )

        budget_reason = (

            llm_budget.get(

                "reason",

                ""

            )

        )

    else:

        estimated_cost = estimate_trip_cost_rule(

            requirements

        )

        budget_reason = (

            "Rule based estimation"

        )

    if budget_sensitive:

        estimated_cost = int(
            estimated_cost
            * 0.80
        )
    flight_cost = int(

        estimated_cost * 0.45

    )

    hotel_cost = int(

        estimated_cost * 0.30

    )

    food_cost = int(

        estimated_cost * 0.10

    )

    transport_cost = int(

        estimated_cost * 0.08

    )

    activities_cost = (

        estimated_cost

        -

        flight_cost

        -

        hotel_cost

        -

        food_cost

        -

        transport_cost

    )

    optimization_suggestions = []
    budget_report = {

        "user_budget":
        user_budget,

        "estimated_trip_cost":
        estimated_cost,

        "flight_cost":

        flight_cost,

        "hotel_cost":

        hotel_cost,

        "food_cost":

        food_cost,

        "transport_cost":

        transport_cost,

        "activities_cost":

        activities_cost,

        "remaining_budget":
        None,

        "budget_status":
        "Unknown",

        "budget_reason":

        budget_reason,

        "optimization_suggestions":

        optimization_suggestions,
    }

    if user_budget:

        remaining_budget = (
            user_budget
            - estimated_cost
        )

        budget_report[
            "remaining_budget"
        ] = remaining_budget

        if remaining_budget >= 0:

            budget_report[
                "budget_status"
            ] = "Within Budget"

        else:

            budget_report[
                "budget_status"
            ] = "Over Budget"

    optimization_suggestions = []

    if (

        budget_report[
            "budget_status"
        ]

        ==

        "Over Budget"

    ):

        optimization_suggestions = (
            (llm_budget or {}).get("suggestions")
            or DEFAULT_SUGGESTIONS
        )

    budget_report[
        "optimization_suggestions"
    ] = optimization_suggestions

    # Kept for when the real flight and hotel prices change the verdict.
    budget_report["saving_ideas"] = (
        (llm_budget or {}).get("suggestions") or DEFAULT_SUGGESTIONS
    )


    activities = log_activity(
        state,
        "Budget Agent",
        "Analyzing trip budget"
    )
    activities.append(
        {
            "time":
            "NOW",

            "agent":
            "Flight Agent",

            "activity":
            "Completed flight research"
        }
    )

    activities.append(
        {
            "time":
            "NOW",

            "agent":
            "Hotel Agent",

            "activity":
            "Completed hotel research"
        }
    )

    activities.append(
        {
            "time":
            "NOW",

            "agent":
            "Visa Agent",

            "activity":
            "Completed visa analysis"
        }
    )

    activities.append(
        {
            "time":
            "NOW",

            "agent":
            "Weather Agent",

            "activity":
            "Completed weather analysis"
        }
    )

    messages = send_agent_message(
        {
            "agent_messages":
            state.get(
                "agent_messages",
                []
            )
        },

        "Budget Agent",

        "Planner Agent",

        budget_report[
            "budget_status"
        ]
    )

    events = state.get(
        "events",
        []
    )

    events.append(
        create_event(
            "budget_analysis",
            "Budget Agent",
            budget_report[
                "budget_status"
            ]
        )
    )
    events.append(
        create_event(
            "task_completion",
            "Flight Agent",
            "Task completed"
        )
    )

    events.append(
        create_event(
            "task_completion",
            "Hotel Agent",
            "Task completed"
        )
    )

    events.append(
        create_event(
            "task_completion",
            "Visa Agent",
            "Task completed"
        )
    )

    events.append(
        create_event(
            "task_completion",
            "Weather Agent",
            "Task completed"
        )
    )

    completed_agents = state.get(
        "completed_agents",
        []
    )


    return {

        "budget_report":
        budget_report,
        "company_tasks":
        updated_tasks,

        "activity_log":
        activities,

        "agent_messages":
        messages,

        "events":
        events,

        "completed_agents":
        state.get(
            "completed_agents",
            []
        )
        +
        [
            "Budget Agent"
        ],

        "active_agent":
        "Budget Agent",

        "messages": [

            AIMessage(
                content=
                "Budget analysis completed"
            )

        ]
    }

def _rupees(amount):
    """₹1,23,456: Indian digit grouping."""
    digits = str(int(amount))
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join(([head] if head else []) + groups + [tail])


def _plural(count, word):
    return f"{count} {word}" + ("" if count == 1 else "s")


def _cheapest(options, key):
    prices = [o.get(key) or 0 for o in options or []]
    prices = [p for p in prices if isinstance(p, (int, float)) and p > 0]
    return min(prices) if prices else 0


def reconcile_budget(budget_report, requirements, flights, hotels,
                     chosen=None):
    """Price flights and the hotel from the options actually found.

    The budget agent runs beside the flight and hotel agents, so it can only
    guess those two lines. Once their results are in, replace the guesses so
    the cost matches what the plan shows. Safe to run more than once.

    `chosen` holds the position of the "flight" and "hotel" the traveller
    picked; without one, the cheapest counts.
    """
    report = dict(budget_report or {})
    if not report.get("estimated_trip_cost"):
        return report

    requirements = requirements or {}
    travelers = max(int(requirements.get("travelers") or 1), 1)
    days = int(requirements.get("days") or 0)
    chosen = chosen or {}
    basis = []

    if "flight" in chosen:
        flights = [flights[chosen["flight"]]]
    if "hotel" in chosen:
        hotels = [hotels[chosen["hotel"]]]

    priced = [f for f in flights or [] if return_fare(f) > 0]
    if priced:
        cheapest = min(priced, key=return_fare)
        fare = _rupees(cheapest["estimated_price"])
        report["flight_cost"] = int(return_fare(cheapest) * travelers)
        people = _plural(travelers, "traveller")
        guess = " (an AI estimate)" if cheapest.get("price_estimated") else ""
        which = (f"the {cheapest.get('airline') or 'flight'} fare you chose"
                 if "flight" in chosen else "the cheapest fare found")
        basis.append(
            f"Flights use {which}, {fare} return{guess}, for {people}."
            if cheapest.get("round_trip") else
            f"Flights use {which}, {fare} each way{guess}, "
            f"for {people} going and coming back."
        )

    night = _cheapest(hotels, "price_per_night")
    if night and days:
        nights = max(days - 1, 1)
        rooms = -(-travelers // 2)
        report["hotel_cost"] = int(night * nights * rooms)
        guessed = any(h.get("price_estimated") for h in hotels
                      if h.get("price_per_night") == night)
        which = (f"{hotels[0].get('hotel_name') or 'the one'}, as you chose"
                 if "hotel" in chosen else "the cheapest one listed")
        basis.append(
            f"The hotel uses {which}, {_rupees(night)} a night "
            f"{'(an AI estimate) ' if guessed else ''}"
            f"for {_plural(nights, 'night')} and {_plural(rooms, 'room')}."
        )

    if not basis:
        return report

    report["estimated_trip_cost"] = sum(
        int(report.get(line) or 0)
        for line in ("flight_cost", "hotel_cost", "food_cost",
                     "transport_cost", "activities_cost")
    )
    report["budget_reason"] = " ".join(
        basis + ["Food, local transport and activities are rough estimates."]
    )

    user_budget = report.get("user_budget") or 0
    if user_budget:
        remaining = user_budget - report["estimated_trip_cost"]
        report["remaining_budget"] = remaining
        report["budget_status"] = (
            "Within Budget" if remaining >= 0 else "Over Budget"
        )
        report["optimization_suggestions"] = (
            report.get("saving_ideas") or DEFAULT_SUGGESTIONS
            if remaining < 0 else []
        )
    return report
