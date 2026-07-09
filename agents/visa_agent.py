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


def visa_agent(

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

    response = tool_check_visa(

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

        visa_report = response.data

    else:

        visa_report = None

    if not visa_report:

        visa_report = {

            "destination":
            destination,

            "visa_required":
            True,

            "processing_days":
            7,

            "visa_type":
            "Tourist Visa",

            "remarks":
            "Standard tourist visa required."

        }

    activities = log_activity(

        state,

        "Visa Agent",

        f"Checking visa requirements for {destination}"

    )

    messages = send_agent_message(

        {

            "agent_messages":

            state.get(

                "agent_messages",

                []

            )

        },

        "Visa Agent",

        "Weather Agent",

        f"Visa analysis completed for {destination}"

    )

    events = state.get(

        "events",

        []

    )

    events.append(

        create_event(

            "visa_check",

            "Visa Agent",

            f"Visa checked for {destination}"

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

            "Visa Agent"

        ):

            task["status"] = "Completed"

    completed_agents = state.get(

        "completed_agents",

        []

    )

    if "Visa Agent" not in completed_agents:

        completed_agents.append(

            "Visa Agent"

        )

    return {

        "visa_report":
        visa_report,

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
        "Visa Agent",
        "tool_logs":
        tool_logs,

        "messages": [

            AIMessage(

                content="Visa check completed"

            )

        ]

    }

def tool_check_visa(

    requirements

):

    response = tool_manager.execute(

        "visa",

        requirements=requirements

    )

    return response



def llm_check_visa(

    requirements

):

    prompt = f"""
You are an AI Visa Consultant.

Analyze visa requirements.

Return ONLY valid JSON.

Schema

{{
    "destination":"",
    "visa_required":true,
    "processing_days":0,
    "visa_type":"",
    "remarks":""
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