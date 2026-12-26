import requests
from config.settings import (
    OPENWEATHER_API_KEY
)
from config.llm import (
    llm_light as llm
)
import time
from config.json_parser import (
    invoke_llm_json
)
from tools.validation import (
    validate_weather
)
from tools.base_tool import (
    BaseTool,
    normalize
)
from tools.tool_response import (
    ToolResponse
)
class WeatherTool(
    BaseTool
):

    def cache_params(self, destination=None, **kwargs):
        return {"destination": normalize(destination)}
    def run(
        self,
        destination,
        **kwargs
    ):
        start = time.perf_counter()
        if not OPENWEATHER_API_KEY:

            fallback = self.llm_weather(
                destination
            )
 
            if fallback:

                return ToolResponse(

                    success=True,

                    tool_name="Weather Tool",

                    source="LLM",

                    metadata={"verified": False},

                    data=fallback

                )

            return ToolResponse(
                success=False,
                tool_name="Weather Tool",
                source="OpenWeather",
                error="OPENWEATHER_API_KEY not found"

            )
        url = (
            "https://api.openweathermap.org/data/2.5/weather"
        )
        params = {

            "q":
            destination,

            "appid":
            OPENWEATHER_API_KEY,

            "units":
            "metric"
        }

        try:

            response = requests.get(

                url,

                params=params,

                timeout=10

            )
            if response.status_code != 200:

                fallback = self.llm_weather(

                    destination

                )

                if fallback:

                    return ToolResponse(

                        success=True,

                        tool_name="Weather Tool",

                        source="LLM",

                        metadata={"verified": False},

                        data=fallback

                    )
                return ToolResponse(

                    success=False,

                    tool_name="Weather Tool",

                    source="OpenWeather",

                    error=response.json().get(
                        "message",
                        "Weather API Error"
                    )
                )
            

            weather = response.json()

            temperature = (

                weather.get(

                    "main",

                    {}

                ).get(

                    "temp",

                    "Unknown"

                )

            )

            condition = (

                weather.get(

                    "weather",

                    [{}]

                )[0].get(

                    "main",

                    "Unknown"

                )

            )

            humidity = (

                weather.get(

                    "main",

                    {}

                ).get(

                    "humidity",

                    "Unknown"

                )

            )

            wind_speed = (

                weather.get(

                    "wind",

                    {}

                ).get(

                    "speed",

                    "Unknown"

                )

            )

            result = validate_weather({

                "destination":
                destination,

                "temperature":
                f"{temperature}°C",

                "condition":
                condition,

                "humidity":
                humidity,

                "wind_speed":
                wind_speed,

                "travel_advice":
                self.generate_advice(

                    condition

                )

            })
            execution_time = (

                time.perf_counter()

                -

                start

            )

            if result is None:

                return ToolResponse(

                    success=False,

                    tool_name="Weather Tool",

                    source="OpenWeather",
                    execution_time=execution_time,
                    error="Malformed weather data"

                )

            return ToolResponse(

                success=True,

                tool_name="Weather Tool",

                source="OpenWeather",
                execution_time=execution_time,
                data=result,
                metadata={"verified": True}

            )

        except requests.exceptions.RequestException as e:

            fallback = self.llm_weather(

                destination

            )

            if fallback:

                return ToolResponse(

                    success=True,

                    tool_name="Weather Tool",

                    source="LLM",

                    metadata={"verified": False},

                    data=fallback

                ) 

            return ToolResponse(

                success=False,

                tool_name="Weather Tool",

                source="OpenWeather",
                error=str(e)

            )

        except Exception as e:

            fallback = self.llm_weather(

                destination

            )

            if fallback:

                return ToolResponse(

                    success=True,

                    tool_name="Weather Tool",

                    source="LLM",

                    metadata={"verified": False},

                    data=fallback

                )

            return ToolResponse(

                success=False,

                tool_name="Weather Tool",

                source="OpenWeather",

                error=str(e)

            )

    def generate_advice(

        self,

        condition

    ):

        condition = condition.lower()

        if "rain" in condition:

            return (

                "Carry an umbrella and waterproof clothing."

            )

        if "snow" in condition:

            return (

                "Carry warm winter clothing."

            )

        if "clear" in condition:

            return (

                "Weather is ideal for sightseeing."

            )

        if "cloud" in condition:

            return (

                "Comfortable weather for outdoor activities."

            )

        if "thunder" in condition:

            return (

                "Avoid outdoor sightseeing during thunderstorms."

            )

        if "mist" in condition:

            return (

                "Drive carefully because visibility may be low."

            )
        return (

            "Check the local forecast before travelling."
        )

    def llm_weather(

        self,

        destination

    ):

        prompt = f"""
You are an AI Weather Travel Advisor.

Estimate the weather for the destination.

Return ONLY valid JSON.

Schema

{{
    "destination":"",
    "temperature":"",
    "condition":"",
    "travel_advice":""
}}

Destination

{destination}
"""

        return validate_weather(
            invoke_llm_json(llm, prompt)
        )