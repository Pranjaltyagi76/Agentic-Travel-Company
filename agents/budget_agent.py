from langchain_core.messages import AIMessage

from memory.activity_logger import (
    log_activity
)
from config.llm import (
    llm
)

from config.json_parser import (

    parse_llm_json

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

def estimate_trip_cost_llm(

    requirements

):

    prompt = f"""
You are an expert travel budget planner.

Estimate the total trip cost.

Consider

- destination

- days

- travel style

- hotel preference

- transportation

Return ONLY JSON.

Example

{{
    "estimated_trip_cost": 42000,
    "reason": "Flights and hotels are moderately expensive."
}}

Requirements

{requirements}
"""

    try:

        response = llm.invoke(

            prompt

        )

        content = response.content.strip()

        result = parse_llm_json(

            content

        ) 
        if result is None:

            return {}
        return result

    except Exception:

        return None

def generate_budget_suggestions(

    requirements,

    budget_report

):

    prompt = f"""
You are a senior travel financial advisor.

The trip exceeds the user's budget.

Suggest practical ways to reduce cost.

Return ONLY JSON.

Example

{{
    "suggestions":[

        "Choose a cheaper hotel",

        "Book economy flights",

        "Reduce trip duration"

    ]
}}

Requirements

{requirements}

Budget Report

{budget_report}
"""

    try:

        response = llm.invoke(

            prompt

        )

        content = response.content.strip()

        result = parse_llm_json(

            content

        )
        if result is None:

            return {}

        return result.get(

            "suggestions",

            []

        )

    except Exception:

        return [

            "Choose a cheaper hotel",

            "Book economy flights"

        ]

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

            generate_budget_suggestions(

                requirements,

                budget_report

            )

        )

    budget_report[
        "optimization_suggestions"
    ] = optimization_suggestions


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