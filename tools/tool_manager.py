from dataclasses import asdict

from tools.cache import cache, make_key, cache_ttl_seconds
from tools.tool_response import ToolResponse

# Bump when a tool's output format changes so stale cache entries are ignored.
_CACHE_VERSION = "2"


class ToolManager:

    def __init__(

        self

    ):

        self.tools = {}

    def register(

        self,

        name,

        tool

    ):

        self.tools[name] = tool

    def execute(

        self,

        tool_name,

        **kwargs

    ):

        tool = self.tools.get(
            tool_name
        )

        if tool is None:

            raise Exception(

                f"{tool_name} not registered."

            )

        ttl = cache_ttl_seconds()
        key = None

        # Serve a fresh, previously-successful result from cache. The version
        # tag invalidates old entries when the tool output format changes
        # (e.g. the INR currency-conversion fix).
        if ttl > 0:
            key = make_key(tool_name, {"_v": _CACHE_VERSION, **kwargs})
            hit = cache.get(key)
            if hit is not None:
                return ToolResponse(**hit)

        response = tool.run(
            **kwargs
        )

        # Only cache genuine successes (never placeholder/failure results).
        if key is not None and getattr(response, "success", False):
            try:
                cache.set(key, asdict(response), ttl=ttl)
            except Exception:
                pass

        return response

from tools.flight_tool import (
    FlightTool
)
from tools.tavily_tools import (
    TavilyTool
)

from tools.hotel_tool import (
    HotelTool
)



from tools.weather_tool import (
    WeatherTool
)

from tools.visa_tool import (
    VisaTool
)
from tools.deals_tool import (
    DealsTool
)
from tools.itinerary_tool import (
    ItineraryTool
)
tool_manager = ToolManager()

tool_manager.register(

    "flight",

    FlightTool()

)

tool_manager.register(

    "hotel",

    HotelTool()

)

tool_manager.register(

    "weather",

    WeatherTool()

)

tool_manager.register(

    "visa",

    VisaTool()

)
tool_manager.register(

    "tavily",

    TavilyTool()

)
tool_manager.register(

    "deals",

    DealsTool()

)
tool_manager.register(

    "itinerary",

    ItineraryTool()

)