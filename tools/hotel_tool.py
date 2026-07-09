from config.llm import (
    llm
)

from config.json_parser import (
    parse_llm_json
)

from tools.base_tool import (
    BaseTool
)

import time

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
    validate_hotels
)


class HotelTool(
    BaseTool
):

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

        # ── Primary source: real hotel data from Amadeus ──────────────────
        if amadeus_client.configured:

            try:

                hotels = validate_hotels(
                    amadeus_client.search_hotels(
                        destination=destination,
                        nights=requirements.get("days", 3),
                        adults=requirements.get("travelers", 1),
                        checkin_date=requirements.get("depart_date") or None,
                        limit=3
                    )
                )

                if hotels:

                    return ToolResponse(
                        success=True,
                        tool_name="Hotel Tool",
                        source="Amadeus",
                        data=hotels,
                        execution_time=(
                            time.perf_counter() - start
                        ),
                        metadata={"verified": True}
                    )

            except Exception:

                pass

        hotel_prices = {

            "Paris": 14000,

            "London": 16000,

            "New York": 18000,

            "Dubai": 12000,

            "Singapore": 11000,

            "Tokyo": 13000,

            "Barcelona": 12000,

            "Rome": 11000,

            "Amsterdam": 13000,

            "Bangkok": 6000,

            "Bali": 5000,

            "Goa": 4500,

            "Delhi": 5000,

            "Mumbai": 6000,

            "Bangalore": 4000

        }

        default_price = hotel_prices.get(

            destination,

            5000

        )

        query = (

            f"best mid range hotels in {destination} with ratings and prices"

        )

        try:

            search = TavilyTool().run(

                query=query

            )

            if search.success:

                prompt = f"""
You are an AI Hotel Search Expert.

The user is travelling to

{destination}

Using ONLY the search results below, extract the best three hotels.

Rules

- Hotels MUST be located in {destination}.
- Ignore hotels from other cities.
- Ignore advertisements.
- Prices MUST be per night.
- Prices MUST be in Indian Rupees (INR).
- If prices are shown in another currency, estimate the INR equivalent.
- Never return a hotel with price 0.
- Never leave hotel_name, location, rating or price empty.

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

                    hotels = result.get(

                        "hotels",

                        []

                    )
                    for hotel in hotels:

                        if not hotel.get(

                            "hotel_name"

                        ):

                            hotel["hotel_name"] = (

                                f"{destination} Hotel"

                            )

                        hotel["location"] = destination

                        price = hotel.get(

                            "price_per_night",

                            0

                        )

                        try:

                            price = int(

                                str(price)

                                .replace(

                                    ",",

                                    ""

                                )

                                .replace(

                                    "₹",

                                    ""

                                )

                                .replace(

                                    "$",

                                    ""

                                )

                                .replace(

                                    "€",

                                    ""

                                )

                            )

                        except:

                            price = 0

                        if price <= 0:

                            price = default_price

                        hotel["price_per_night"] = price

                        rating = hotel.get(

                            "rating",

                            4.0

                        )

                        try:

                            rating = float(

                                rating

                            )

                        except:

                            rating = 4.0

                        hotel["rating"] = rating
                    
                    hotels = validate_hotels(
                        sorted(

                            hotels,

                            key=lambda hotel:

                            hotel.get(

                                "price_per_night",

                                999999

                            )

                        )
                    )
                    execution_time = (

                        time.perf_counter()

                        -

                        start

                    )

                    if hotels:

                        return ToolResponse(

                            success=True,

                            tool_name="Hotel Tool",

                            source="Tavily + LLM",

                            data=hotels,

                            execution_time=execution_time,

                            metadata={"verified": False}

                        )

        except Exception:

            pass

        try:

            prompt = f"""
You are an AI Hotel Search Engine.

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

            response = llm.invoke(

                prompt

            )

            result = parse_llm_json(

                response.content

            )

            if result is not None:

                hotels = result.get(

                    "hotels",

                    []

                )
                for hotel in hotels:

                    if not hotel.get(

                        "hotel_name"

                    ):

                        hotel["hotel_name"] = (

                            f"{destination} Hotel"

                        )

                    hotel["location"] = destination

                    price = hotel.get(

                        "price_per_night",

                        0

                    )

                    try:

                        price = int(

                            str(price)

                            .replace(

                                ",",

                                ""

                            )

                            .replace(

                                "₹",

                                ""

                            )

                            .replace(

                                "$",

                                ""

                            )

                            .replace(

                                "€",

                                ""

                            )

                        )

                    except:

                        price = 0

                    if price <= 0:

                        price = default_price

                    hotel["price_per_night"] = price

                    rating = hotel.get(

                        "rating",

                        4.0

                    )

                    try:

                        rating = float(

                            rating

                        )

                    except:

                        rating = 4.0

                    hotel["rating"] = rating
                
                hotels = validate_hotels(
                    sorted(

                        hotels,

                        key=lambda hotel:

                        hotel.get(

                            "price_per_night",

                            999999

                        )

                    )
                )
                execution_time = (

                    time.perf_counter()

                    -

                    start

                )

                if hotels:

                    return ToolResponse(

                        success=True,

                        tool_name="Hotel Tool",

                        source="LLM",

                        data=hotels,

                        execution_time=execution_time,

                        metadata={"verified": False}

                    )

        except Exception:

            pass

        execution_time = (

            time.perf_counter()

            -

            start

        )

        # Reached only when every real/estimated source failed.
        return ToolResponse(


            success=False,

            tool_name="Hotel Tool",

            source="Dummy",

            error="No hotel data from Amadeus/Tavily/LLM; using placeholder",

            metadata={"verified": False},

            execution_time=execution_time,

            data=[

                {

                    "hotel_name":

                    f"{destination} Grand Hotel",

                    "location":

                    destination,

                    "price_per_night":

                    3500,

                    "rating":

                    4.5

                }

            ]

        )