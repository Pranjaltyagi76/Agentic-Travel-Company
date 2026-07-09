from langchain_core.messages import AIMessage

from config.llm import (
    llm
)

from config.json_parser import (
    parse_llm_json
)

from tools.tool_manager import (
    tool_manager
)

from memory.activity_logger import (
    log_activity
)

from memory.message_board import (
    send_agent_message
)

from memory.stream_events import (
    create_event
)


def flight_agent(
    state
):

    requirements = state.get(
        "extracted_requirements",
        {}
    )

    destination = requirements.get(

        "destination",

        "Unknown"

    )

    response = tool_search_flights(

        requirements

    )

    tool_logs = state.get(

        "tool_logs",

        []

    )

    tool_logs.append(

        {

            "tool":

            response.tool_name,

            "source":

            response.source,

            "success":

            response.success,

            "execution_time":

            round(

                response.execution_time,

                3

            )

        }

    )

    if response.success:

        flight_options = response.data

    else:

        flight_options = None

    if not flight_options:

        flight_options = [

            {

                "destination":
                destination,

                "airline":
                "IndiGo",

                "departure":
                "08:30",

                "arrival":
                "10:45",

                "estimated_price":
                6500

            }

        ]

    flight_options = sorted(

        flight_options,

        key=lambda flight:

        flight.get(

            "estimated_price",

            999999

        )

    )

    # Honest data-quality signal from the tool: verified=True only for real
    # inventory (Amadeus). LLM/Tavily estimates and the placeholder fallback
    # are unverified.
    flight_verified = bool(
        response.success
        and response.metadata.get("verified", False)
    )

    flight_source = response.source

    best_flight = flight_options[0]

    activities = log_activity(

        state,

        "Flight Agent",

        f"Searching flights for {destination}"

    )

    messages = send_agent_message(

        {

            "agent_messages":

            state.get(

                "agent_messages",

                []

            )

        },

        "Flight Agent",

        "Hotel Agent",

        f"Flights found for {destination}"

    )

    events = state.get(

        "events",

        []

    )

    events.append(

        create_event(

            "flight_search",

            "Flight Agent",

            f"Flights found for {destination}"

        )

    )

    company_tasks = state.get(

        "company_tasks",

        []

    )

    for task in company_tasks:

        if (

            task["assigned_to"]

            ==

            "Flight Agent"

        ):

            task["status"] = "Completed"

    completed_agents = state.get(

        "completed_agents",

        []

    )

    if "Flight Agent" not in completed_agents:

        completed_agents.append(

            "Flight Agent"

        )

    return {

        "flight_options":
        flight_options,

        "best_flight":
        best_flight,

        "flight_verified":
        flight_verified,

        "flight_source":
        flight_source,

        "company_tasks":
        company_tasks,

        "activity_log":
        activities,

        "agent_messages":
        messages,

        "events":
        events,

        "completed_agents":
        completed_agents,

        "active_agent":
        "Flight Agent",

        "tool_logs":
        tool_logs,

        "messages": [

            AIMessage(

                content="Flight search completed"

            )

        ]

    }


def tool_search_flights(

    requirements

):

    response = tool_manager.execute(

        "flight",

        requirements=requirements

    )

    return response


def llm_search_flights(

    requirements

):

    prompt = f"""
You are an AI Flight Search Agent.

Find the best three flight options.

Return ONLY valid JSON.

Schema

{{
    "flights":[

        {{
            "destination":"",
            "airline":"",
            "departure":"",
            "arrival":"",
            "estimated_price":0
        }}

    ]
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

            return None

        return result.get(

            "flights",

            []

        )

    except Exception:

        return []