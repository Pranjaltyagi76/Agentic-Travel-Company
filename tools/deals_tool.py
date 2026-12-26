from config.llm import (
    llm_light as llm
)

import time

from config.json_parser import (
    invoke_llm_json
)

from tools.validation import (
    validate_deals
)

from tools.base_tool import (
    BaseTool,
    normalize
)

from tools.tool_response import (
    ToolResponse
)

from tools.tavily_tools import (
    TavilyTool,
    search_context
)


class DealsTool(
    BaseTool
):

    cache_ttl = 24 * 3600

    def cache_params(self, destination=None, **kwargs):
        return {"destination": normalize(destination)}

    def run(

        self,

        destination,

        **kwargs

    ):

        start = time.perf_counter()

        query = (
            f"""
Best travel deals for {destination}

Include:

MakeMyTrip coupons

Booking.com discounts

Agoda hotel offers

Expedia hotel offers

Travel promotions
"""
        )

        try:

            search = TavilyTool().run(

                query=query

            )

            if search.success:

                prompt = f"""
You are a travel savings expert.

Using the search results below,
summarize the best available travel deals.

Return ONLY valid JSON.

Schema

{{
    "offers":[

        {{

            "platform":"",

            "title":"",

            "coupon":"",

            "description":"",

            "expiry":""

        }}

    ]
}}

Search Results

{search_context(search.data)}
"""

                offers = validate_deals(
                    invoke_llm_json(llm, prompt)
                )

                if offers:

                    execution_time = (

                        time.perf_counter()

                        -

                        start

                    )

                    return ToolResponse(

                        success=True,

                        tool_name="Deals Tool",

                        source="Tavily + LLM",

                        data={

                            "offers":

                            offers

                        },

                        execution_time=execution_time,

                        metadata={"verified": False}

                    )

        except Exception:

            pass

        try:

            prompt = f"""
You are a travel deals expert.

Suggest realistic travel discounts
for {destination}.

Return ONLY JSON.

Schema

{{
    "offers":[

        {{

            "platform":"",

            "title":"",

            "coupon":"",

            "description":"",

            "expiry":""

        }}

    ]
}}
"""

            offers = validate_deals(
                invoke_llm_json(llm, prompt)
            )

            if offers:

                execution_time = (

                    time.perf_counter()

                    -

                    start

                )

                return ToolResponse(

                    success=True,

                    tool_name="Deals Tool",

                    source="LLM",

                    data={

                        "offers":

                        offers

                    },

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

        return ToolResponse(

            success=False,

            tool_name="Deals Tool",

            source="Dummy",

            error="No deals from Tavily/LLM; using placeholder",

            metadata={"verified": False},

            execution_time=execution_time,

            data={

                "offers":[

                    {

                        "platform":

                        "MakeMyTrip",

                        "title":

                        "Flat 10% OFF",

                        "coupon":

                        "WELCOME10",

                        "description":

                        "Applicable on selected flights and hotels.",

                        "expiry":

                        "Limited Period"

                    },

                    {

                        "platform":

                        "Booking.com",

                        "title":

                        "Genius Discount",

                        "coupon":

                        "Automatic",

                        "description":

                        "Up to 15% off Genius properties.",

                        "expiry":

                        "Ongoing"

                    },

                    {

                        "platform":

                        "Agoda",

                        "title":

                        "Summer Sale",

                        "coupon":

                        "SUMMER",

                        "description":

                        "Up to 20% off participating hotels.",

                        "expiry":

                        "Limited Period"

                    },

                    {

                        "platform":

                        "Expedia",

                        "title":

                        "Member Price",

                        "coupon":

                        "Automatic",

                        "description":

                        "Extra savings for logged-in members.",

                        "expiry":

                        "Ongoing"

                    }

                ]

            }

        )