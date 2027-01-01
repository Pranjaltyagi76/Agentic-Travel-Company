import time

from config.json_parser import invoke_llm_json
from config.llm import llm_light as llm
from tools.base_tool import BaseTool, normalize
from tools.currency import in_rupees, is_in
from tools.tavily_tools import TavilyTool, search_context
from tools.tool_response import ToolResponse
from tools.validation import validate_hotels

_SCHEMA = """{
    "hotels":[
        {
            "hotel_name":"",
            "location":"",
            "price_per_night":0,
            "currency":"",
            "price_estimated":false,
            "rating":0.0,
            "rating_estimated":false
        }
    ]
}"""

_DEFAULT_PREFERENCE = "mid range"

# A night costs something between these, in rupees; anything else is a mistake.
_LOWEST, _HIGHEST = 300, 500_000


def _search_prompt(preference, destination, results):
    return f"""
You are an AI Hotel Search Expert.
The user is travelling to {destination} and prefers {preference} hotels.
Using ONLY the search results below, extract the best three hotels.

Rules
- Hotels MUST be located in {destination}. Ignore other cities.
- Ignore advertisements.
- Copy "price_per_night" exactly as the results give it, as a plain number.
  Never convert it. For a range, use the lowest price.
- "currency" is that price's three-letter code, such as INR, USD, EUR or IDR.
  Work out which currency a bare "$" or "Rp" means from the page.
- If a hotel's price is not given, estimate a realistic one in INR and set
  "price_estimated" to true. Never return 0.
- Copy "rating" exactly as the results give it, without converting it.
  If none is given, estimate a realistic guest rating out of 5 and set
  "rating_estimated" to true. Never return 0.
- Never leave hotel_name or location empty.

Return ONLY valid JSON.

Schema
{_SCHEMA}

Search Results
{results}
"""


def _estimate_prompt(preference, destination):
    return f"""
You are an AI Hotel Search Expert.
Suggest three real {preference} hotels in {destination}.
"price_per_night" is in Indian Rupees, as a plain number, never 0.
"currency" is "INR".
"rating" is out of 5.
Return ONLY valid JSON.

Schema
{_SCHEMA}
"""


def _mark_estimates(hotels, results):
    """Flag every price and rating that the search results don't give.

    The model says which ones it estimated, but it can forget to, so a number
    that isn't in the results counts as an estimate too.
    """
    return [
        {
            **hotel,
            "price_estimated": bool(hotel.get("price_estimated"))
            or not is_in(hotel.get("price_per_night"), results),
            "rating_estimated": bool(hotel.get("rating_estimated"))
            or not is_in(hotel.get("rating"), results),
        }
        for hotel in hotels if isinstance(hotel, dict)
    ]


def _ask(prompt, destination, results=""):
    result = invoke_llm_json(llm, prompt)
    if not isinstance(result, dict):
        return []
    rows = result.get("hotels")
    rows = _mark_estimates(rows if isinstance(rows, list) else [], results)
    # Rows without a usable price are dropped by the validator.
    hotels = [
        {**hotel, "location": hotel["location"] or destination}
        for hotel in validate_hotels(in_rupees(
            rows, "price_per_night", _LOWEST, _HIGHEST))
    ]
    return sorted(hotels, key=lambda hotel: hotel["price_per_night"])


class HotelTool(BaseTool):

    cache_ttl = 24 * 3600

    def cache_params(self, requirements=None, **kwargs):
        requirements = requirements or {}
        return {
            "destination": normalize(requirements.get("destination")),
            "preference": normalize(
                requirements.get("hotel_preference") or _DEFAULT_PREFERENCE
            ),
        }

    def run(self, requirements, **kwargs):

        start = time.perf_counter()
        destination = requirements.get("destination") or ""
        preference = requirements.get("hotel_preference") or _DEFAULT_PREFERENCE

        def respond(source, hotels, success=True, error=""):
            return ToolResponse(
                success=success,
                tool_name="Hotel Tool",
                source=source,
                data=hotels,
                error=error,
                execution_time=time.perf_counter() - start,
                # See FlightTool: no live inventory source, never verified.
                metadata={"verified": False},
            )

        # The dates stay out of the search: with them it finds seasonal guides
        # instead of pages with room rates.
        search = TavilyTool().run(
            query=(
                f"best {preference} hotels in {destination} "
                "with ratings and prices"
            )
        )

        if search.success:
            results = search_context(search.data)
            hotels = _ask(
                _search_prompt(preference, destination, results),
                destination,
                results,
            )
            if hotels:
                return respond("Tavily + LLM", hotels)

        hotels = _ask(_estimate_prompt(preference, destination), destination)
        if hotels:
            return respond("LLM", hotels)

        # Every source failed; see FlightTool.
        return respond(
            "Dummy",
            [{
                "hotel_name": f"{destination} Grand Hotel",
                "location": destination,
                "price_per_night": 3500,
                "rating": 4.5,
            }],
            success=False,
            error="No hotel data from Tavily/LLM; using placeholder",
        )
