from langchain_core.messages import AIMessage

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


def itinerary_agent(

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

    response = tool_generate_itinerary(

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

        itinerary = response.data

    else:

        itinerary = []

    if not itinerary:

        itinerary = [

            {

                "day":

                1,

                "breakfast":

                "Local Cafe",

                "morning_activity":

                f"Explore {destination}",

                "lunch":

                "Popular Restaurant",

                "afternoon_activity":

                "City Sightseeing",

                "dinner":

                "Fine Dining",

                "places":

                [destination]

            }

        ]

    activities = log_activity(

        state,

        "Itinerary Agent",

        f"Generating itinerary for {destination}"

    )

    messages = send_agent_message(

        {

            "agent_messages":

            state.get(

                "agent_messages",

                []

            )

        },

        "Itinerary Agent",

        "Supervisor Agent",

        f"Itinerary generated for {destination}"

    )

    events = state.get(

        "events",

        []

    )

    events.append(

        create_event(

            "itinerary_generated",

            "Itinerary Agent",

            f"Itinerary generated for {destination}"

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

            "Itinerary Agent"

        ):

            task["status"] = "Completed"

    completed_agents = state.get(

        "completed_agents",

        []

    )

    if "Itinerary Agent" not in completed_agents:

        completed_agents.append(

            "Itinerary Agent"

        )

    return {

        "itinerary":

        itinerary,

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

        "Itinerary Agent",

        "tool_logs":

        tool_logs,

        "messages": [

            AIMessage(

                content="Itinerary generation completed"

            )

        ]

    }


def tool_generate_itinerary(

    requirements

):

    response = tool_manager.execute(

        "itinerary",

        requirements=requirements

    )

    return response