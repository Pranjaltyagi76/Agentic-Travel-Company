from config.llm import (
    llm
)
import time

from config.json_parser import (
    parse_llm_json
)

from tools.base_tool import (
    BaseTool
)

from tools.tool_response import (
    ToolResponse
)
from tools.tavily_tools import (
    TavilyTool
)
from tools.amadeus_client import (
    amadeus_client
)
from tools.validation import (
    validate_flights
)

class FlightTool(
    BaseTool
):

    def run(

        self,

        requirements,

        **kwargs

    ):

        start_time = time.perf_counter()

        destination = requirements.get(

            "destination",

            ""

        )

        # ── Primary source: real flight data from Amadeus ─────────────────
        if amadeus_client.configured:

            try:

                flights = validate_flights(
                    amadeus_client.search_flights(
                        destination=destination,
                        origin=requirements.get("origin", "Delhi"),
                        depart_date=requirements.get("depart_date") or None,
                        adults=requirements.get("travelers", 1),
                        limit=3
                    )
                )

                if flights:

                    return ToolResponse(
                        success=True,
                        tool_name="Flight Tool",
                        source="Amadeus",
                        data=flights,
                        execution_time=(
                            time.perf_counter() - start_time
                        ),
                        metadata={"verified": True}
                    )

            except Exception:

                pass

        query = (

            f"best flights to {destination} from India airline airfare"

        )

        try:

            search = TavilyTool().run(

                query=query

            )

            if search.success:

                prompt = f"""
You are an AI Flight Search Expert.

The user is travelling FROM India TO {destination}.

Using ONLY the search results below, extract the best three flight options.

Rules

- Origin must always be India.
- Destination must always be {destination}.
- Ignore flights to any other country.
- Ignore hotel information.
- Ignore advertisements.
- Prices MUST be in Indian Rupees (INR).
- If the search result contains USD, EUR or other currencies, estimate an equivalent INR price.
- Never leave destination, airline, departure, arrival or estimated_price empty.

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

Search Results

{search.data}
"""

                response = llm.invoke(

                    prompt

                )

                result = parse_llm_json(

                    response.content

                )

                if result is not None:
                    flights = result.get(

                        "flights",

                        []

                    )

                    for flight in flights:

                        flight.setdefault(

                            "destination",

                            destination

                        ) 
                        flight["destination"] = destination

                        flight.setdefault(

                            "airline",

                            "Unknown"

                        )

                        flight.setdefault(

                            "departure",

                            "N/A"

                        )

                        flight.setdefault(

                            "arrival",

                            "N/A"

                        )

                        flight.setdefault(

                            "estimated_price",

                            0

                        )

                    flights = validate_flights(flights)

                    execution_time = (

                        time.perf_counter()

                        -

                        start_time

                    )

                    if flights:

                        return ToolResponse(

                            success=True,

                            tool_name="Flight Tool",

                            source="Tavily + LLM",

                            data=flights,

                            execution_time=execution_time,

                            metadata={"verified": False}

                        )

        except Exception:

            pass

        try:

            prompt = f"""
You are an AI Flight Search Engine.

Find the best three flights.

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

            response = llm.invoke(

                prompt

            )

            result = parse_llm_json(

                response.content

            )

            if result is not None:

                flights = result.get(

                    "flights",

                    []

                )

                for flight in flights:

                    flight.setdefault(

                        "destination",

                        destination

                    )

                    if not flight.get(

                        "airline"

                    ):

                        flight["airline"] = "Unknown"

                    flight.setdefault(

                        "departure",

                        "India"

                    )

                    flight.setdefault(

                        "arrival",

                        destination

                    )

                    flight.setdefault(

                        "estimated_price",

                        0

                    )
                price = flight.get(

                    "estimated_price",

                    0

                )

                try:

                    price = int(

                        str(price)

                       .replace(",", "")

                       .replace("₹", "")

                       .replace("$", "")

                       .replace("€", "")

                    )

                except:

                    price = 0

                if price <= 0:

                    price = 15000

                flight["estimated_price"] = price

                flights = validate_flights(flights)

                execution_time = (

                    time.perf_counter()

                    -

                    start_time

                )

                if flights:

                    return ToolResponse(

                        success=True,

                        tool_name="Flight Tool",

                        source="LLM",

                        data=flights,

                        execution_time=execution_time,

                        metadata={"verified": False}

                    )

        except Exception:

            pass

        execution_time = (

            time.perf_counter()

            -

            start_time

        )

        # Reached only when every real/estimated source failed. success=False
        # so callers can detect a genuine failure; placeholder data is still
        # provided (verified=False) so the UI isn't empty.
        return ToolResponse(

            success=False,

            tool_name="Flight Tool",

            source="Dummy",

            error="No flight data from Amadeus/Tavily/LLM; using placeholder",

            data=[

                {

                    "destination":

                    destination,

                    "airline":

                    "IndiGo",

                    "departure":

                    "08:00",

                    "arrival":

                    "10:30",

                    "estimated_price":

                    6500

                }

            ],

            execution_time=execution_time,

            metadata={"verified": False}

        )