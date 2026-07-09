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
def llm_supervisor_review(

    requirements,

    budget_report,

    flight_options,

    hotel_options,

    visa_report,

    weather_report

):

    prompt = f"""
You are the CEO of an AI Travel Company.

Review all agent outputs.

Return ONLY valid JSON.

Schema

{{
    "approval": true,
    "quality_score": 90,
    "remarks":[
        ""
    ],
    "corrective_actions":[
        {{
            "agent":"",
            "issue":"",
            "action":""
        }}
    ]
}}

Requirements

{requirements}

Budget Report

{budget_report}

Flight Options

{flight_options}

Hotel Options

{hotel_options}

Visa Report

{visa_report}

Weather Report

{weather_report}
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

        return result

    except Exception:

        return {}

def supervisor_agent(state):

    requirements = state.get(
        "extracted_requirements",
        {}
    )

    budget_report = state.get(
        "budget_report",
        {}
    )

    flight_options = state.get(
        "flight_options",
        []
    )

    hotel_options = state.get(
        "hotel_options",
        []
    )

    visa_report = state.get(
        "visa_report",
        {}
    )

    weather_report = state.get(
        "weather_report",
        {}
    )

    tasks = state.get(
        "company_tasks",
        []
    )

    completed_tasks = 0

    for task in tasks:

        if (
            task.get("status")
            ==
            "Completed"
        ):

            completed_tasks += 1

    approved = True

    reasons = []
    quality_score = 100

    budget_review = "PASS"

    flight_review = "PASS"

    hotel_review = "PASS"

    visa_review = "PASS"

    weather_review = "PASS"

    corrective_actions = []

    if not flight_options:

        approved = False

        flight_review = "FAIL"

        quality_score -= 20

        reasons.append(
            "Flight results missing"
        )

        corrective_actions.append(
            {
                "agent":
                "Flight Agent",

                "issue":
                "Flight results missing",

                "action":
                "Search flights again"
            }
        )

    if not hotel_options:

        approved = False
        hotel_review = "FAIL"

        quality_score -= 20

        reasons.append(
            "Hotel results missing"
        )

        corrective_actions.append(
            {
                "agent":
                "Hotel Agent",

                "issue":
                "Hotel results missing",

                "action":
                "Research hotels again"
            }
        )

    if not visa_report:

        approved = False
        visa_review = "FAIL"

        quality_score -= 20
        reasons.append(
            "Visa report missing"
        )
        corrective_actions.append(
            {
                "agent":
                "Visa Agent",

                "issue":
                "Visa report missing",

                "action":
                "Perform visa analysis again"
            }
        )

    if not weather_report:

        approved = False
        weather_review = "FAIL"

        quality_score -= 20
        reasons.append(
            "Weather report missing"
        )
        corrective_actions.append(
            {
                "agent":
                "Weather Agent",

                "issue":
                "Weather report missing",

                "action":
                "Perform weather analysis again"
            }
        )
    if (

        budget_report.get(
            "budget_status"
        )

        !=

        "Within Budget"

    ):

        approved = False

        reasons.append(
            "Budget exceeds user limit"
        )

        budget_review = "FAIL"

        quality_score -= 20

        corrective_actions.append(
            {
                "agent":
                "Budget Agent",

                "issue":
                "Budget exceeded",

                "action":
                "Reduce travel cost"
            }
        )
    llm_review = llm_supervisor_review(

        requirements,

        budget_report,

        flight_options,

        hotel_options,

        visa_report,

        weather_report

    )
    if llm_review is None:

        llm_review = {}


    supervisor_report = {

        "destination":
        requirements.get(
            "destination"
        ),

        "completed_tasks":
        completed_tasks,

        "total_tasks":
        len(tasks),

        "budget_status":
        budget_report.get(
            "budget_status"
        ),

        "budget_review":
        budget_review,

        "flight_review":
        flight_review,

        "hotel_review":
        hotel_review,

        "visa_review":
        visa_review,

        "weather_review":
        weather_review,

        "quality_score":
        llm_review.get(

            "quality_score",

            quality_score

        ),

        "approval":

        approved

        and

        llm_review.get(

            "approval",

            True

        ),

        "remarks":
        llm_review.get(

            "remarks",

            reasons

        ),
       
        "corrective_actions":
        llm_review.get(

            "corrective_actions",

            corrective_actions

        )

    }
    flight_name = "Not Available"

    if flight_options:

        flight_name = flight_options[0].get(

            "airline",

            "Not Available"

        )
    hotel_name = "Not Available"

    if hotel_options:

        hotel_name = hotel_options[0].get(

            "hotel_name",

            "Not Available"

        )

 
    flight_confidence = (
        "Verified (live inventory)"
        if state.get("flight_verified")
        else f"Estimated ({state.get('flight_source', 'N/A')})"
    )

    hotel_confidence = (
        "Verified (live inventory)"
        if state.get("hotel_verified")
        else f"Estimated ({state.get('hotel_source', 'N/A')})"
    )

    final_plan = f"""
Destination: {requirements.get('destination')}

Days: {requirements.get('days')}

Budget: ₹{requirements.get('budget')}

Budget Status:
{budget_report.get('budget_status')}

Flight Selected:
{flight_name}
Flight Data: {flight_confidence}

Hotel Selected:
{hotel_name}
Hotel Data: {hotel_confidence}

Weather:
{weather_report.get('condition')}

Trip Approved:
{llm_review.get("approval", approved)}

Quality Score:
{llm_review.get("quality_score", quality_score)}/100

"""

    activities = log_activity(
        state,
        "Supervisor Agent",
        "Reviewing company outputs"
    )

    messages = send_agent_message(
        state,
        "Supervisor Agent",
        "Company",
        "Final review completed"
    )

    events = []

    events.append(
        create_event(
            "supervisor_review",
            "Supervisor Agent",
            "Review completed"
        )
    )

    return {

        "supervisor_report":
        supervisor_report,

        "trip_approved":

        approved

        and

        llm_review.get(

            "approval",

            True

        ),

        "final_plan":
        final_plan,

        "activity_log":
        activities,

        "agent_messages":
        messages,

        "events":
        events,

        "active_agent":
        "Supervisor Agent",

        "completed_agents":
        state.get(
            "completed_agents",
            []
        )
        +
        [
            "Supervisor Agent"
        ],

        "corrective_actions":

        llm_review.get(

            "corrective_actions",

            corrective_actions

        ),
    }