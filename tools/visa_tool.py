
from state.trip_details import DEFAULT_PASSPORT
from tools.base_tool import (
    BaseTool,
    normalize
)
import time
from tools.tool_response import (
    ToolResponse
)

from tools.tavily_tools import (
    TavilyTool,
    search_context
)

from config.llm import (
    llm_light as llm
)

from config.json_parser import (
    invoke_llm_json
)

from tools.validation import (
    validate_visa
)


class VisaTool(
    BaseTool
):

    # Visa rules depend only on the destination and change rarely.
    cache_ttl = 7 * 24 * 3600

    def cache_params(self, requirements=None, **kwargs):
        requirements = requirements or {}
        return {
            "destination": normalize(requirements.get("destination")),
            "passport": normalize(
                requirements.get("passport") or DEFAULT_PASSPORT),
        }

    def run(

        self,

        requirements,

        **kwargs

    ):
        start = time.perf_counter()
        execution_time = 0
        destination = requirements.get(

            "destination",

            ""

        )

        passport = requirements.get("passport") or DEFAULT_PASSPORT

        query = (

            f"{destination} tourist visa requirements "
            f"for {passport} passport holders"

        )

        search = TavilyTool().run(

            query=query

        )

        if not search.success:

            return ToolResponse(

                success=False,

                tool_name="Visa Tool",

                source="Tavily",

                error=search.error

            )

        prompt = f"""
You are a travel visa expert.

Summarize the search results for a tourist travelling to the
destination on a passport issued by {passport}.

If the destination is inside {passport}, no visa is needed: set "visa_required" to
false, "processing_days" to 0 and "visa_type" to "Not required".

Destination

{destination}

Return ONLY valid JSON.

Schema

{{
    "destination":"",
    "visa_required": true,
    "processing_days": 0,
    "visa_type": "",
    "remarks": ""
}}

Search Results

{search_context(search.data)}
"""

        visa = validate_visa(
            invoke_llm_json(llm, prompt)
        )

        execution_time = (

            time.perf_counter()

            -

            start

        )

        if visa is None:

            return ToolResponse(

                success=False,

                tool_name="Visa Tool",

                source="LLM",
                execution_time=execution_time,
                error="Invalid or malformed visa JSON"

            )

        return ToolResponse(

            success=True,

            tool_name="Visa Tool",

            source="Tavily + LLM",
            execution_time=execution_time,
            data=visa,
            metadata={"verified": False}

        )