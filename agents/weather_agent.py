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


def weather_agent(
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

    response = tool_weather_analysis(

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

    if response.success:

        weather_report = response.data

    else:

        weather_report = None

    if not weather_report:

        weather_report = {

            "destination":
            destination,

            "temperature":
            "30°C",

            "condition":
            "Sunny",

            "travel_advice":
            "Weather is suitable for travel."

        }

    activities = log_activity(

        state,

        "Weather Agent",

        f"Checking weather for {destination}"

    )

    messages = send_agent_message(

        {

            "agent_messages":

            state.get(

                "agent_messages",

                []

            )

        },

        "Weather Agent",

        "Supervisor Agent",

        f"Weather analysis completed for {destination}"

    )

    events = state.get(

        "events",

        []

    )

    events.append(

        create_event(

            "weather_check",

            "Weather Agent",

            f"Weather checked for {destination}"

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

            "Weather Agent"

        ):

            task["status"] = "Completed"

    completed_agents = state.get(

        "completed_agents",

        []

    )

    if "Weather Agent" not in completed_agents:

        completed_agents.append(

            "Weather Agent"

        )

    return {

        "weather_report":
        weather_report,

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
        "Weather Agent",

        "tool_logs":
        tool_logs,

        "messages": [

            AIMessage(

                content="Weather check completed"

            )

        ]

    }


def tool_weather_analysis(

    destination

):

    response = tool_manager.execute(

        "weather",

        destination=destination

    )

    return response

def llm_weather_analysis(

    requirements

):

    prompt = f"""
You are an AI Weather Travel Advisor.

Analyze the expected weather.

Return ONLY valid JSON.

Schema

{{
    "destination":"",
    "temperature":"",
    "condition":"",
    "travel_advice":""
}}

Requirements

{requirements}
"""

    try:

        response = llm.invoke(

            prompt

        )

        result = parse_llm_json(

            response.content

        )

        if result is None:

            return None

        return result

    except Exception:

        return {}