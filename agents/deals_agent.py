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


def deals_agent(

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

    response = tool_search_deals(

        destination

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

    # Empty when nothing checkable was found. Never fill in sample offers:
    # they look like real coupon codes.
    deals_report = (
        response.data if response.success else None
    ) or {"offers": []}

    activities = log_activity(

        state,

        "Deals Agent",

        f"Searching travel deals for {destination}"

    )

    messages = send_agent_message(

        {

            "agent_messages":

            state.get(

                "agent_messages",

                []

            )

        },

        "Deals Agent",

        "Supervisor Agent",

        f"Travel deals collected for {destination}"

    )

    events = state.get(

        "events",

        []

    )

    events.append(

        create_event(

            "travel_deals",

            "Deals Agent",

            f"Deals collected for {destination}"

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
            "Deals Agent"
        ):

            task["status"] = "Completed"

    completed_agents = state.get(

        "completed_agents",

        []

    )

    if "Deals Agent" not in completed_agents:

        completed_agents.append(

            "Deals Agent"

        )

    return {

        "deals_report":

        deals_report,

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

        "Deals Agent",

        "tool_logs":

        tool_logs,

        "messages":[

            AIMessage(

                content="Travel deals collected"

            )

        ]

    }


def tool_search_deals(

    destination

):

    response = tool_manager.execute(

        "deals",

        destination=destination

    )

    return response
