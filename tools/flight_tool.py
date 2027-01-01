import time

from config.json_parser import invoke_llm_json
from config.llm import llm_light as llm
from tools.base_tool import BaseTool, normalize
from tools.currency import in_rupees, is_in
from tools.tavily_tools import TavilyTool, search_context
from tools.tool_response import ToolResponse
from state.trip_details import travel_month
from tools.validation import validate_flights

_SCHEMA = """{
    "flights":[
        {
            "destination":"",
            "airline":"",
            "departure":"",
            "arrival":"",
            "estimated_price":0,
            "currency":"",
            "fare_type":""
        }
    ]
}"""

_DEFAULT_ORIGIN = "Delhi"

# An economy fare is between these, in rupees; anything else is a mistake.
_LOWEST, _HIGHEST = 1_000, 500_000


def _when(month):
    return f" in {month}" if month else ""


def _search_prompt(origin, destination, month, results):
    return f"""
You are an AI Flight Search Expert.
The user is travelling FROM {origin}, India TO {destination}{_when(month)}.
Using ONLY the search results below, extract the best three flight options.

Rules
- Ignore flights to any destination other than {destination}.
- Ignore hotel information and advertisements.
- Prefer fares for the time of travel when the results give them.
- "estimated_price" is the economy fare for one adult, copied exactly as the
  results give it, as a plain number. Never convert, double or halve it.
  For a range, use the lowest price.
- "fare_type" is "return" if that fare covers going and coming back, or
  "one way" if it covers one direction. If a page gives both, use the return
  fare. If it doesn't say, use "one way".
- "currency" is that price's three-letter code, such as INR, USD, EUR or IDR.
  Work out which currency a bare "$" or "Rp" means from the page.
- "departure" and "arrival" are times if the results give them, otherwise
  the departure and arrival cities.
- "airline" is the airline that flies, never a website that sells tickets.
- Never leave airline, departure, arrival or estimated_price empty.

Return ONLY valid JSON.

Schema
{_SCHEMA}

Search Results
{results}
"""


def _estimate_prompt(origin, destination, month):
    return f"""
You are an AI Flight Search Expert.
Estimate three realistic flight options from {origin}, India to {destination}{_when(month)}.
"estimated_price" is the return economy fare for one adult, going and coming
  back, in Indian Rupees, as a plain number. "currency" is "INR" and
  "fare_type" is "return".
Return ONLY valid JSON.

Schema
{_SCHEMA}
"""


# Sites that sell tickets, and other things models give as the airline.
_SELLERS = ("kayak", "cleartrip", "makemytrip", "skyscanner", "expedia",
            "goibibo", "ixigo", "yatra", "easemytrip", "trip.com", "momondo",
            "google", "booking.com", "cheapflights", "agoda", "happyfares",
            "various", "multiple")


def _is_airline(name):
    return not any(site in str(name or "").lower() for site in _SELLERS)


def _is_return(fare_type):
    words = str(fare_type or "").lower()
    return "return" in words or "round" in words


def _ask(prompt, destination, results=""):
    result = invoke_llm_json(llm, prompt)
    if not isinstance(result, dict):
        return []
    rows = result.get("flights")
    # A fare the results don't give is a guess. Telling the model that it may
    # guess makes it do so even when they do give one, so it isn't told.
    rows = [{**row, "price_estimated":
             not is_in(row.get("estimated_price"), results)}
            for row in rows if isinstance(row, dict)
            ] if isinstance(rows, list) else []
    # Rows without a usable price are dropped by the validator.
    rows = in_rupees(rows, "estimated_price", _LOWEST, _HIGHEST)
    return validate_flights([
        {**row, "destination": destination,
         "round_trip": _is_return(row.get("fare_type"))}
        for row in rows if _is_airline(row.get("airline"))
    ])


class FlightTool(BaseTool):

    cache_ttl = 24 * 3600

    def cache_params(self, requirements=None, **kwargs):
        requirements = requirements or {}
        return {
            "destination": normalize(requirements.get("destination")),
            "origin": normalize(requirements.get("origin") or _DEFAULT_ORIGIN),
            "month": travel_month(requirements),
            # Fares saved before this didn't say which ones are guesses.
            "fares": "marked",
        }

    def run(self, requirements, **kwargs):

        start = time.perf_counter()
        destination = requirements.get("destination") or ""
        origin = requirements.get("origin") or _DEFAULT_ORIGIN
        month = travel_month(requirements)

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
            query=f"return flights from {origin} India to {destination} "
                  f"airline airfare{_when(month)}"
        )

        if search.success:
            results = search_context(search.data)
            flights = _ask(
                _search_prompt(origin, destination, month, results),
                destination, results)
            if flights:
                return respond("Tavily + LLM", flights)

        flights = _ask(
            _estimate_prompt(origin, destination, month), destination)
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
