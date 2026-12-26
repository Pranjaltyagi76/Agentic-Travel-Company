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


def hotel_agent(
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

    response = tool_search_hotels(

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

        hotel_options = response.data

    else:

        hotel_options = None

    if not hotel_options:

        hotel_options = [

            {

                "hotel_name":
                f"{destination} Grand Hotel",

                "location":
                destination,

                "price_per_night":
                3500,

                "rating":
                4.4

            }

        ]

    hotel_options = sorted(

        hotel_options,

        key=lambda hotel:

        hotel.get(

            "price_per_night",

            999999

        )

    )

    # Honest data-quality signal (see flight_agent): verified only for live inventory.
    hotel_verified = bool(
        response.success
        and response.metadata.get("verified", False)
    )

    hotel_source = response.source

    best_hotel = hotel_options[0]

    activities = log_activity(

        state,

        "Hotel Agent",

        f"Searching hotels in {destination}"

    )

    messages = send_agent_message(

        {

            "agent_messages":

            state.get(

                "agent_messages",

                []

            )

        },

        "Hotel Agent",

        "Visa Agent",

        f"Hotels found in {destination}"

    )

    events = state.get(

        "events",

        []

    )

    events.append(

        create_event(

            "hotel_search",

            "Hotel Agent",

            f"Hotels found in {destination}"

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

            "Hotel Agent"

        ):

            task["status"] = "Completed"

    completed_agents = state.get(

        "completed_agents",

        []

    )

    if "Hotel Agent" not in completed_agents:

        completed_agents.append(

            "Hotel Agent"

        )

    return {

        "hotel_options":
        hotel_options,

        "best_hotel":
        best_hotel,

        "hotel_verified":
        hotel_verified,

        "hotel_source":
        hotel_source,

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
        "Hotel Agent",

        "tool_logs":
        tool_logs,
        "messages": [

            AIMessage(

                content="Hotel search completed"

            )

        ]

    }

def tool_search_hotels(

    requirements

):

    response = tool_manager.execute(

        "hotel",

        requirements=requirements

    )

    return response


def llm_search_hotels(

    requirements

):

    prompt = f"""
You are an AI Hotel Search Agent.

Find the best three hotels.

Return ONLY valid JSON.

Schema

{{
    "hotels":[

        {{
            "hotel_name":"",
            "location":"",
            "price_per_night":0,
            "rating":0.0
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

            "hotels",

            []

        )

    except Exception:

        return []