from langchain_core.messages import AIMessage
from config.llm import (
    llm
)
from config.json_parser import (
    invoke_llm_json
)
from state.trip_details import (
    DEFAULT_PASSPORT,
    clean_date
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
from config.logging_config import (
    get_logger
)

import re
from datetime import date

logger = get_logger(__name__)
def extract_requirements(
    query
):

    requirements = {

        "destination": None,

        "origin": "Delhi",

        "depart_date": "",

        "days": None,

        "budget": None
    }

    query_lower = query.lower()

    # ----------------------------------
    # DAYS EXTRACTION
    # ----------------------------------

    day_patterns = [

        r"(\d+)\s*day",

        r"(\d+)\s*days",

        r"for\s*(\d+)\s*days"
    ]

    for pattern in day_patterns:

        match = re.search(
            pattern,
            query_lower
        )

        if match:

            requirements["days"] = int(
                match.group(1)
            )

            break

    # ----------------------------------
    # WEEK SUPPORT
    # ----------------------------------

    week_match = re.search(
        r"(\d+)\s*week",
        query_lower
    )

    if week_match:

        requirements["days"] = (
            int(
                week_match.group(1)
            )
            * 7
        )

    # ----------------------------------
    # BUDGET : LAKH
    # ----------------------------------

    lakh_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(lakh|lac)",
        query_lower
    )

    if lakh_match:

        requirements["budget"] = int(

            float(
                lakh_match.group(1)
            )

            * 100000
        )

    # ----------------------------------
    # BUDGET : UNDER 50000
    # ----------------------------------

    if requirements["budget"] is None:

        budget_match = re.search(
            r"(?:under|budget|within)\s*₹?\s*(\d+)",
            query_lower
        )

        if budget_match:

            requirements["budget"] = int(
                budget_match.group(1)
            )

    # ----------------------------------
    # DESTINATION EXTRACTION
    # ----------------------------------

    destination_patterns = [

        r"trip to ([a-zA-Z ]+)",

        r"visit ([a-zA-Z ]+)",

        r"go to ([a-zA-Z ]+)",

        r"travel to ([a-zA-Z ]+)"
    ]

    for pattern in destination_patterns:

        match = re.search(
            pattern,
            query,
            re.IGNORECASE
        )

        if match:

            destination = (
                match.group(1)
                .strip()
            )

            for sep in [
                " under",
                " for",
                " budget",
                " from",
                " on",
                " in "
            ]:

                destination = destination.split(sep)[0]

            requirements[
                "destination"
            ] = destination.strip().title()

            break

    # ----------------------------------
    # ORIGIN EXTRACTION (departure city)
    # ----------------------------------

    origin_match = re.search(
        r"from ([a-zA-Z ]+)",
        query,
        re.IGNORECASE
    )

    if origin_match:

        origin = origin_match.group(1).strip()

        for sep in [" to", " on", " for", " under", " budget", " in "]:

            origin = origin.split(sep)[0]

        origin = origin.strip()

        if origin:

            requirements["origin"] = origin.title()

    return requirements

def llm_extract_requirements(

    query,

    memory_summary,

    budget_sensitive,

    destination_history

):

    today = date.today().isoformat()

    prompt = f"""
You are a Senior AI Travel Planner.

You have access to company memory.

Use previous customer preferences whenever useful.

==============================

COMPANY MEMORY

{memory_summary}

==============================

Destination History

{destination_history}

==============================

Budget Sensitive

{budget_sensitive}

==============================

Current User Request

{query}

==============================

Return ONLY valid JSON.

Today's date is {today}.

Return exactly this schema.

{{
    "destination": "",
    "main_town": "",
    "origin": "",
    "depart_date": "",
    "days": 0,
    "budget": 0,
    "travelers": 1,
    "passport": "",
    "travel_style": "",
    "hotel_preference": "",
    "transport_preference": "",
    "food_preference": "",
    "interests": [],
    "special_requests": ""
}}

Rules

- Never explain.
- Never use markdown.
- Return only JSON.
- Consider previous trips.
- If budget_sensitive=True then recommend economical planning.
- "origin" is the departure city. If the user does not mention one, use "Delhi".
- "main_town" is the town or city in the destination where most travellers
  stay, such as Denpasar for Bali, Tokyo for Japan or Leh for Ladakh. If the
  destination is itself a town or city, repeat it.
- "depart_date" MUST be an absolute date in YYYY-MM-DD format. Resolve
  relative phrases ("next month", "this weekend", "in December") using today's
  date. If no date is mentioned, return "".
- "passport" is the country that issued the travellers' passports. If the
  current request does not say, return "India".
"""

    try:

        requirements = invoke_llm_json(llm, prompt)

        if not isinstance(requirements, dict):
            raise ValueError("no usable JSON from the model")
        required_keys = [

            "destination",

            "origin",

            "depart_date",

            "days",

            "budget",

            "travelers",

            "passport",

            "travel_style",

            "hotel_preference",

            "transport_preference",

            "food_preference",

            "interests",

            "special_requests"

        ]

        for key in required_keys:

            if key not in requirements:

                if key == "interests":

                    requirements[key] = []

                elif key in [

                    "days",

                    "budget",

                    "travelers"

                ]:

                    requirements[key] = 0

                else:

                    requirements[key] = ""

        # Origin defaults to Delhi so flight search always has a departure city.
        if not requirements.get("origin"):

            requirements["origin"] = "Delhi"

        return requirements

    except Exception as exc:

        logger.warning(
            "LLM requirement extraction failed, using regex fallback: %s",
            exc
        )

        return None

def planner_agent(
    state
):

    user_query = state[
        "user_query"
    ]
    memory_summary = state.get(
        "memory_summary",
        ""
    )
    budget_sensitive = state.get(

        "budget_sensitive",

        False

    )

    destination_history = state.get(

        "destination_history",

        []

    )
    requirements = llm_extract_requirements(

        user_query,

        memory_summary,

        budget_sensitive,

        destination_history

    )

    if not requirements:

        requirements = extract_requirements(
            user_query
        )

    requirements["depart_date"] = clean_date(
        requirements.get("depart_date")
    )
    requirements["passport"] = (
        str(requirements.get("passport") or "").strip()
        or DEFAULT_PASSPORT
    )

    # What they picked in the form beats what we read in their words.
    requirements = {
        **requirements,
        **(state.get("trip_details") or {})
    }

    logger.info(
        "Planner requirements extracted: %s",
        requirements
    )

    logger.debug(
        "budget_sensitive=%s | destination_history=%s | memory_summary=%s",
        budget_sensitive,
        destination_history,
        memory_summary
    )

    tasks = generate_tasks(
        requirements
    )

    activities = log_activity(
        state,
        "Planner Agent",
        "Extracting travel requirements"
    )
    messages = []

    for task in tasks:

        messages = send_agent_message(

            {
                "agent_messages":
                messages
            },

            "Planner Agent",
            task["assigned_to"],
            task["task"]
        )

    
    events = []

    events.append(
        create_event(
            "agent_started",
            "Planner Agent",
            "Started analysis"
        )
    )

    events.append(
        create_event(
            "requirements_extracted",
            "Planner Agent",
            str(
                requirements
            )
        )
    )
    events.append(
        create_event(
            "tasks_created",
            "Planner Agent",
            f"{len(tasks)} tasks created"
        )
    )
    events.append(
        create_event(
            "task_assignment",
            "Planner Agent",
            f"{len(tasks)} tasks assigned"
        )
    )

    events.append(
        create_event(
            "message_sent",
            "Planner Agent",
            "Requirements sent"
        )
    )

    events.append(
        create_event(
            "agent_completed",
            "Planner Agent",
            "Planning completed"
        )
    )

    return {

        "extracted_requirements":
        requirements,

        "budget_sensitive":
        budget_sensitive,

        "company_tasks":
        tasks,

        "activity_log":
        activities,

        "agent_messages":
        messages,

        "events":
        events,

        "active_agent":
        "Planner Agent",

        "completed_agents":
        state.get(
            "completed_agents",
            []
        )
        +
        [
            "Planner Agent"
        ],

        "messages": [

            AIMessage(
                content=
                "Planner completed analysis"
            )

        ]
    }

def generate_tasks(
    requirements
):

    tasks = []

    task_id = 1

    destination = requirements.get(
        "destination"
    )

    if destination:

        tasks.append(
            {
                "task_id":
                task_id,

                "task":
                f"Find flights for {destination}",

                "assigned_to":
                "Flight Agent",

                "status":
                "Assigned"
            }
        )

        task_id += 1

        tasks.append(
            {
                "task_id":
                task_id,

                "task":
                f"Find hotels in {destination}",

                "assigned_to":
                "Hotel Agent",

                "status":
                "Assigned"
            }
        )

        task_id += 1

    tasks.append(
        {
            "task_id":
            task_id,

            "task":
            "Check visa requirements",

            "assigned_to":
            "Visa Agent",

            "status":
            "Assigned"
        }
    )

    task_id += 1

    tasks.append(
        {
            "task_id":
            task_id,

            "task":
            "Check weather forecast",

            "assigned_to":
            "Weather Agent",

            "status":
            "Assigned"
        }
    )

    task_id += 1

    tasks.append(
        {
            "task_id":
            task_id,

            "task":
            "Find travel deals and discounts",

            "assigned_to":
            "Deals Agent",

            "status":
            "Assigned"
        }
    )

    task_id += 1

    tasks.append(
        {
            "task_id":
            task_id,

            "task":
            f"Generate {requirements.get('days', 3)} day itinerary",

            "assigned_to":
            "Itinerary Agent",

            "status":
            "Assigned"
        }
    )

    return tasks