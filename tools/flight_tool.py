import time

from config.json_parser import invoke_llm_json
from config.llm import llm_light as llm
from tools.base_tool import BaseTool, normalize
from tools.currency import in_rupees
from tools.tavily_tools import TavilyTool, search_context
from tools.tool_response import ToolResponse
from tools.validation import validate_flights

_SCHEMA = """{
    "flights":[
        {
            "destination":"",
            "airline":"",
            "departure":"",
            "arrival":"",
            "estimated_price":0,
            "currency":""
        }
    ]
}"""

_DEFAULT_ORIGIN = "Delhi"

# A one-way economy fare is between these, in rupees; anything else is a mistake.
_LOWEST, _HIGHEST = 1_000, 500_000


def _search_prompt(origin, destination, results):
    return f"""
You are an AI Flight Search Expert.
The user is travelling FROM {origin}, India TO {destination}.
Using ONLY the search results below, extract the best three flight options.

Rules
- Ignore flights to any destination other than {destination}.
- Ignore hotel information and advertisements.
- "estimated_price" is the one-way economy fare for one adult, copied exactly
  as the results give it, as a plain number. Never convert it.
  For a range, use the lowest price.
- "currency" is that price's three-letter code, such as INR, USD, EUR or IDR.
  Work out which currency a bare "$" or "Rp" means from the page.
- "departure" and "arrival" are times if the results give them, otherwise
  the departure and arrival cities.
- Never leave airline, departure, arrival or estimated_price empty.

Return ONLY valid JSON.

Schema
{_SCHEMA}

Search Results
{results}
"""


def _estimate_prompt(origin, destination):
    return f"""
You are an AI Flight Search Expert.
Estimate three realistic flight options from {origin}, India to {destination}.
"estimated_price" is the one-way economy fare for one adult, in Indian
  Rupees, as a plain number. "currency" is "INR".
Return ONLY valid JSON.

Schema
{_SCHEMA}
"""


def _ask(prompt, destination):
    result = invoke_llm_json(llm, prompt)
    if not isinstance(result, dict):
        return []
    # Rows without a usable price are dropped by the validator.
    return [
        {**flight, "destination": destination}
        for flight in validate_flights(in_rupees(
            result.get("flights"), "estimated_price", _LOWEST, _HIGHEST))
    ]


class FlightTool(BaseTool):

    cache_ttl = 24 * 3600

    def cache_params(self, requirements=None, **kwargs):
        requirements = requirements or {}
        return {
            "destination": normalize(requirements.get("destination")),
            "origin": normalize(requirements.get("origin") or _DEFAULT_ORIGIN),
        }

    def run(self, requirements, **kwargs):

        start = time.perf_counter()
        destination = requirements.get("destination") or ""
        origin = requirements.get("origin") or _DEFAULT_ORIGIN

        def respond(source, flights, success=True, error=""):
            return ToolResponse(
                success=success,
                tool_name="Flight Tool",
                source=source,
                data=flights,
                error=error,
                execution_time=time.perf_counter() - start,
                # No live inventory source is wired up, so nothing here is
                # verified. A real fares API should set this to True.
                metadata={"verified": False},
            )

        search = TavilyTool().run(
            query=f"flights from {origin} India to {destination} airline airfare"
        )

        if search.success:
            flights = _ask(
                _search_prompt(origin, destination, search_context(search.data)),
                destination,
            )
            if flights:
                return respond("Tavily + LLM", flights)

        flights = _ask(_estimate_prompt(origin, destination), destination)
        if flights:
            return respond("LLM", flights)

        # Every source failed. success=False lets callers detect that;
        # placeholder data is still supplied so the UI isn't empty.
        return respond(
            "Dummy",
            [{
                "destination": destination,
                "airline": "IndiGo",
                "departure": "08:00",
                "arrival": "10:30",
                "estimated_price": 6500,
            }],
            success=False,
            error="No flight data from Tavily/LLM; using placeholder",
        )
