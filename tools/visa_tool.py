import json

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

from config.llm import (
    llm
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

        query = (

            f"{destination} tourist visa requirements for Indian passport"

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

Summarize the search results.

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

{json.dumps(search.data)}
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