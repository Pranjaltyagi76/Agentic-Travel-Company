from config.llm import (
    llm
)

from config.json_parser import (
    invoke_llm_json
)

from tools.validation import (
    validate_itinerary
)

from tools.base_tool import (
    BaseTool,
    normalize
)

import time

from tools.tool_response import (
    ToolResponse
)


class ItineraryTool(
    BaseTool
):

    cache_ttl = 24 * 3600

    def cache_params(self, requirements=None, **kwargs):
        requirements = requirements or {}
        return {
            "destination": normalize(requirements.get("destination")),
            "days": requirements.get("days"),
            "interests": sorted(
                normalize(i) for i in requirements.get("interests") or []
            ),
        }

    def run(

        self,

        requirements,

        **kwargs

    ):

        start = time.perf_counter()

        destination = requirements.get(

            "destination",

            ""

        )

        days = requirements.get(

            "days",

            3

        )

        interests = requirements.get(

            "interests",

            []

        )

        prompt = f"""
You are an expert AI Travel Planner.

Generate a realistic day-wise itinerary.

Destination

{destination}

Trip Duration

{days} days

Interests

{interests}

Rules

- Generate exactly {days} days.
- Every day must include:
    - Breakfast
    - Morning Activity
    - Lunch
    - Afternoon Activity
    - Dinner
- Activities must match the user's interests.
- Do not repeat attractions.
- Keep travel practical.
- "places" MUST list the specific, real, named attractions/landmarks
  visited that day (e.g. "Baga Beach", "Fort Aguada") so they can be shown
  on a map. Use proper place names only, not generic phrases.
- Return ONLY valid JSON.

Schema

{{
    "itinerary":[

        {{
            "day":1,

            "breakfast":"",

            "morning_activity":"",

            "lunch":"",

            "afternoon_activity":"",

            "dinner":"",

            "places":[]

        }}

    ]
}}
"""

        try:

            result = invoke_llm_json(llm, prompt)

            itinerary = validate_itinerary(
                (result or {}).get("itinerary", [])
            )

            execution_time = (

                time.perf_counter()

                -

                start

            )

            if itinerary:

                return ToolResponse(

                    success=True,

                    tool_name="Itinerary Tool",

                    source="LLM",

                    data=itinerary,

                    execution_time=execution_time,

                    metadata={"verified": False}

                )

        except Exception:

            pass

        # Reached when the LLM produced no valid itinerary. success=False marks
        # a genuine failure; placeholder data is still supplied for the UI.
        execution_time = (

            time.perf_counter()

            -

            start

        )

        return ToolResponse(

            success=False,

            tool_name="Itinerary Tool",

            source="Dummy",

            error="No valid itinerary from LLM; using placeholder",

            metadata={"verified": False},

            execution_time=execution_time,

            data=[

                {

                    "day": 1,

                    "breakfast": "Local Cafe",

                    "morning_activity": f"Explore {destination}",

                    "lunch": "Popular Restaurant",

                    "afternoon_activity": "City Sightseeing",

                    "dinner": "Fine Dining",

                    "places": [destination]

                }

            ]

        )