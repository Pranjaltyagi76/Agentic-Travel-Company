from memory.activity_logger import (
    log_activity
)
from memory.message_board import (
    send_agent_message
)
from memory.stream_events import (
    create_event
)
from config.llm import (
    llm
)

from config.json_parser import (

    invoke_llm_json

)

def _shorten(text, limit):
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _itinerary_text(itinerary, max_chars=160):
    """The day plan in few tokens: one line per day."""
    fields = ("breakfast", "morning_activity", "lunch",
              "afternoon_activity", "dinner")
    lines = []
    for day in itinerary or []:
        if not isinstance(day, dict):
            continue
        parts = [_shorten(str(day.get(f) or ""), max_chars) for f in fields]
        lines.append(f"Day {day.get('day')}: " + " | ".join(p for p in parts if p))
    return "\n".join(lines) or "None"


def llm_critic_review(
    requirements,
    critic_report,

    budget_report,

    flight_options,

    hotel_options,

    visa_report,

    weather_report,

    itinerary=None

):

    prompt = f"""
You are an Independent Travel Quality Auditor.

Review the complete travel plan.

Return ONLY valid JSON.

Schema

{{
    "critic_score":0,

    "critic_verdict":"",

    "strengths":[

        ""

    ],

    "weaknesses":[

        ""

    ],

    "recommendations":[

        ""

    ]
}}

Rules
- "critic_score" is an integer from 0 to 100.
- "critic_verdict" is one of APPROVED, WARNING or REJECTED.
- Judge the plan against what the traveller asked for.
- An empty field, or a budget of 0, means the traveller did not say. Never
  lower the score or list a weakness for that.
- A hotel rating of 0 means the rating wasn't found. Don't list that.
- "price_estimated" or "rating_estimated" means the pages we searched didn't
  give one. The traveller can see that, so don't list it.
- A flight's "estimated_price" is for one adult: there and back if
  "round_trip" is true, otherwise one way. The budget covers everyone both ways.
- Day-by-day entries ending in "…" were shortened for this review. Don't
  call them incomplete.
- Give at most three strengths, weaknesses and recommendations.
- Check the day-by-day plan against the traveller's interests and food
  preference, and name the day when something doesn't fit. Don't call
  anything missing that the plan already includes.

Traveller Requirements

{requirements}

Audit Report

{critic_report}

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

Day-by-Day Plan

{_itinerary_text(itinerary)}
"""

    return invoke_llm_json(llm, prompt)

def critic_agent(state):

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
    quality_score = 100
    budget_audit = {

        "status":
        "PASS",

        "remarks":
        "Budget looks reasonable"
    }
    flight_audit = {
        "status":
        "PASS",
        "remarks":
        "Flight options look valid"
    }
    hotel_audit = {

        "status":
        "PASS",

        "remarks":
        "Hotel options look valid"
    }
    visa_audit = {

        "status":
        "PASS",

        "remarks":
        "Visa information looks valid"
    }
    weather_audit = {

        "status":
        "PASS",

        "remarks":
        "Weather information looks valid"
    }

    if (
        budget_report.get(
            "budget_status"
        )
        ==
        "Over Budget"
    ):

        budget_audit = {

            "status":
            "FAIL",

            "remarks":
            "Trip exceeds user budget"
        }
        quality_score -= 20

    if not flight_options:

        flight_audit = {

            "status":
            "FAIL",

            "remarks":
            "No flight options available"
        }

        quality_score -= 20

    else:

        first_flight = flight_options[0]

        if (

            first_flight.get(
                "estimated_price",
                0
            )

            <=

            0

        ):

            flight_audit = {

                "status":
                "FAIL",

                "remarks":
                "Invalid flight pricing"
            }

            quality_score -= 10

    if not hotel_options:

        hotel_audit = {

            "status":
            "FAIL",

            "remarks":
            "No hotel options available"
        }

        quality_score -= 20

    else:

        first_hotel = hotel_options[0]

        if (

            first_hotel.get(
                "price_per_night",
                0
            )

            <=

            0

        ):

            hotel_audit = {

                "status":
                "FAIL",

                "remarks":
                "Invalid hotel pricing"
            }

            quality_score -= 10

    if not visa_report:

        visa_audit = {

            "status":
            "FAIL",

            "remarks":
            "Visa report missing"
        }

        quality_score -= 20

    else:

        if (

            "visa_required"
            not in
            visa_report

        ):

            visa_audit = {

                "status":
                "FAIL",

                "remarks":
                "Incomplete visa information"
            }

            quality_score -= 10

    if not weather_report:

        weather_audit = {

            "status":
            "FAIL",

            "remarks":
            "Weather report missing"
        }

        quality_score -= 20

    else:

        if (

            "temperature"
            not in
            weather_report

        ):

            weather_audit = {

                "status":
                "FAIL",

                "remarks":
                "Incomplete weather information"
            }

            quality_score -= 10

        elif (

            "condition"
            not in
            weather_report

        ):

            weather_audit = {

                "status":
                "FAIL",

                "remarks":
                "Weather condition missing"
            }

            quality_score -= 10

    critic_report = {

        "budget_audit":
        budget_audit,

        "flight_audit":
        flight_audit,

        "hotel_audit":
        hotel_audit,

        "visa_audit":
        visa_audit,

        "weather_audit":
        weather_audit
    }
    llm_review = llm_critic_review(

        requirements,

        critic_report,

        budget_report,

        flight_options,

        hotel_options,

        visa_report,

        weather_report,

        state.get("itinerary")

    )

    # The LLM review is advisory: invoke_llm_json returns None when the model
    # replies with empty or malformed JSON (most likely under rate limiting).
    # Fall back to an empty dict so every .get() below keeps its rule-based
    # default instead of crashing the node. Mirrors the supervisor's guard.
    if not isinstance(llm_review, dict):

        llm_review = {}

    audit_results = [

        budget_audit["status"],

        flight_audit["status"],

        hotel_audit["status"],

        visa_audit["status"],

        weather_audit["status"]

    ]

    passed_audits = len(

        [

            audit

            for audit in audit_results

            if audit == "PASS"

        ]

    )

    total_audits = len(
        audit_results
    )

    critic_score = int(

        (
            passed_audits
            /
            total_audits
        )

        * 100

    )

    rule_based_verdict = "REJECTED"

    if critic_score >= 80:

        rule_based_verdict = "APPROVED"

    elif critic_score >= 60:

        rule_based_verdict = "WARNING"

    critic_score = llm_review.get(

        "critic_score",

        critic_score

    )

    critic_verdict = llm_review.get(

        "critic_verdict",

        rule_based_verdict

    )

    activities = log_activity(
        state,
        "Critic Agent",
        "Reviewing travel plan"
    )

    messages = send_agent_message(
        state,
        "Critic Agent",
        "Supervisor Agent",
        "Starting independent review"
    )

    events = []

    events.append(
        create_event(
            "critic_review",
            "Critic Agent",
            "Review started"
        )
    )

    return {

        "critic_report":
        {

            **critic_report,

            "critic_score":
            critic_score,

            "critic_verdict":
            critic_verdict,

            "passed_audits":
            passed_audits,

            "total_audits":
            total_audits,

            "strengths":

            llm_review.get(

                "strengths",

                []

            ),

            "weaknesses":

            llm_review.get(

                "weaknesses",

                []

            ),

            "recommendations":

            llm_review.get(

                "recommendations",

                []

            )
        },

        "critic_score":
        critic_score,

        "critic_verdict":
        critic_verdict,

        "critic_feedback":

        llm_review.get(

            "recommendations",

            [

                budget_audit["remarks"],

                flight_audit["remarks"],

                hotel_audit["remarks"],

                visa_audit["remarks"],

                weather_audit["remarks"],

                f"Overall Verdict: {critic_verdict}",

                f"Score: {critic_score}/100"

            ]

        ),

        "activity_log":
        activities,

        "agent_messages":
        messages,

        "events":
        events,

        "active_agent":
        "Critic Agent",
        "completed_agents":
        state.get(
            "completed_agents",
            []
        )
        +
        [
            "Critic Agent"
        ]
    }