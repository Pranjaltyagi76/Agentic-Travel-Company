"""The weather for the days of the trip.

Days close enough get a forecast. Later ones get what those dates were like in
past years. Both come from Open-Meteo, which needs no key but is free only for
sites that don't make money, and asks for a credit where the data is shown.
Without dates, or if Open-Meteo is down, it is today's weather from
OpenWeather. "kind" in the report says which of these it is.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import requests

from config.json_parser import invoke_llm_json
from config.llm import llm_light as llm
from config.logging_config import get_logger
from config.settings import OPENWEATHER_API_KEY
from state.trip_details import MAX_DAYS, clean_date
from tools.base_tool import BaseTool, normalize
from tools.geocoding import find_place
from tools.tool_response import ToolResponse
from tools.validation import validate_weather

logger = get_logger(__name__)

_FORECAST = "https://api.open-meteo.com/v1/forecast"
_PAST = "https://archive-api.open-meteo.com/v1/archive"
_TODAY = "https://api.openweathermap.org/data/2.5/weather"
_TIMEOUT = 10

# Forecasts cover today and 15 more days; one less, because it may still be
# yesterday at the destination.
_FORECAST_DAYS = 14
_PAST_YEARS = 5
_FEWEST_YEARS = 3
# Short trips would otherwise rest on a handful of days.
_MARGIN = timedelta(3)

_RAIN_MM = 1    # A "rain day", as weather services count them.
_SNOW_CODES = {71, 73, 75, 77, 85, 86}


def _trip_dates(requirements):
    """The first and last day of the trip, or None if it has no dates."""
    first = clean_date(requirements.get("depart_date"))
    if not first:
        return None
    try:
        days = int(requirements.get("days") or 1)
    except (TypeError, ValueError):
        days = 1
    first = date.fromisoformat(first)
    return first, first + timedelta(min(max(days, 1), MAX_DAYS) - 1)


def _daily(url, at, first, last):
    """Each day's (high, low, rain in mm, weather code) from Open-Meteo."""
    response = requests.get(url, timeout=_TIMEOUT, params={
        "latitude": at[0], "longitude": at[1], "timezone": "auto",
        "start_date": first.isoformat(), "end_date": last.isoformat(),
        "daily": "temperature_2m_max,temperature_2m_min,"
                 "precipitation_sum,weather_code",
    })
    response.raise_for_status()
    daily = response.json()["daily"]
    rows = zip(daily["temperature_2m_max"], daily["temperature_2m_min"],
               daily["precipitation_sum"], daily["weather_code"])
    return [row for row in rows if None not in row[:3]]


def _year_earlier(day, years):
    try:
        return day.replace(year=day.year - years)
    except ValueError:    # 29 February
        return day.replace(year=day.year - years, day=28)


def _past_days(at, first, last):
    """The same dates, and a few around them, in each of the past years."""
    # Skip years whose days haven't all been measured yet.
    newest = 1
    while (_year_earlier(last, newest) + _MARGIN
           > date.today() - timedelta(7)):
        newest += 1

    def one_year(years):
        try:
            return _daily(_PAST, at, _year_earlier(first, years) - _MARGIN,
                          _year_earlier(last, years) + _MARGIN)
        except Exception as exc:
            logger.warning("Past weather failed: %s", type(exc).__name__)
            return []

    with ThreadPoolExecutor(_PAST_YEARS) as pool:
        found = [days for days in pool.map(
            one_year, range(newest, newest + _PAST_YEARS)) if days]
    if len(found) < _FEWEST_YEARS:
        return [], 0
    return [day for days in found for day in days], len(found)


def _describe(days, usual):
    """Temperature, rain and what to pack, in words."""
    high = round(sum(day[0] for day in days) / len(days))
    low = round(sum(day[1] for day in days) / len(days))
    wet = [day for day in days if day[2] >= _RAIN_MM]
    snowy = sum(day[3] in _SNOW_CODES for day in wet) * 2 > len(wet)
    falls = "snow" if snowy else "rain"

    tenths = round(len(wet) / len(days) * 10)
    if usual:
        condition = (
            "mostly dry" if tenths == 0
            else f"{falls} on most days" if tenths >= 9
            else f"{falls} on about {tenths} days in 10" if tenths > 1
            else f"{falls} on about 1 day in 10")
    elif not wet:
        condition = "dry"
    elif len(days) == 1:
        condition = f"{falls} likely"
    else:
        condition = f"{falls} on {len(wet)} of {len(days)} days"

    advice = []
    if high >= 28:
        advice.append("Pack light clothes and sunscreen.")
    if low < 0:
        advice.append("Pack a heavy coat, gloves and warm layers.")
    elif low < 12:
        advice.append("Pack warm layers for the mornings and evenings.")
    if tenths >= 3:
        advice.append("Bring waterproof shoes." if snowy
                      else "Bring a rain jacket or an umbrella.")
    return {
        "temperature": f"{low} to {high}°C",
        "condition": condition,
        "travel_advice": " ".join(advice),
    }


def _for_dates(at, first, last):
    """A forecast, or what is usual if it's too early for one. May raise."""
    horizon = date.today() + timedelta(_FORECAST_DAYS)
    covered = min(last, horizon)
    # A forecast for the first day or two says little about a long trip.
    if ((covered - first).days + 1) * 2 >= (last - first).days + 1:
        days = _daily(_FORECAST, at, first, covered)
        if days:
            return {"kind": "forecast", "start": first.isoformat(),
                    "end": covered.isoformat(), **_describe(days, False)}
    days, years = _past_days(at, first, last)
    if not days:
        return None
    return {"kind": "usual", "start": first.isoformat(),
            "end": last.isoformat(), "years": years, **_describe(days, True)}


_ADVICE = {
    "rain": "Carry an umbrella and waterproof clothing.",
    "snow": "Carry warm winter clothing.",
    "clear": "Weather is ideal for sightseeing.",
    "cloud": "Comfortable weather for outdoor activities.",
    "thunder": "Avoid outdoor sightseeing during thunderstorms.",
    "mist": "Drive carefully because visibility may be low.",
}


def _today(at, destination):
    """Today's weather from OpenWeather. May raise."""
    where = {"lat": at[0], "lon": at[1]} if at else {"q": destination}
    response = requests.get(_TODAY, timeout=_TIMEOUT, params={
        **where, "appid": OPENWEATHER_API_KEY, "units": "metric"})
    response.raise_for_status()
    found = response.json()
    condition = found["weather"][0]["main"]
    return {
        "kind": "now",
        "temperature": f"{found['main']['temp']}°C",
        "condition": condition,
        "humidity": found["main"].get("humidity"),
        "wind_speed": (found.get("wind") or {}).get("speed"),
        "travel_advice": next(
            (advice for word, advice in _ADVICE.items()
             if word in condition.lower()),
            "Check the local forecast before travelling."),
    }


def _estimate(place, dates):
    when = f" around {dates[0]:%d %B}" if dates else " at this time of year"
    found = invoke_llm_json(llm, f"""
You are an AI Weather Travel Advisor.
Estimate the usual weather in {place}{when}.
Return ONLY valid JSON.

Schema

{{
    "temperature":"",
    "condition":"",
    "travel_advice":""
}}
""")
    if not isinstance(found, dict) or not found.get("temperature"):
        return None
    return {**{key: found.get(key) or "" for key in (
        "temperature", "condition", "travel_advice")}, "kind": "estimate"}


def _place(requirements):
    """The town to check, and where it is if a map knows it.

    "Bali" or "Japan" on a map is a point in the mountains, far colder than
    where people stay, so the planner also names a town.
    """
    destination = requirements.get("destination") or ""
    town = requirements.get("main_town") or ""
    if town and normalize(town) != normalize(destination):
        found = find_place(f"{town}, {destination}")
        if found:
            return town, found[:2]
    found = find_place(destination) if destination else None
    return destination, found and found[:2]


class WeatherTool(BaseTool):

    def cache_params(self, requirements=None, **kwargs):
        requirements = requirements or {}
        dates = _trip_dates(requirements)
        return {
            "destination": normalize(requirements.get("destination")),
            "town": normalize(requirements.get("main_town")),
            "dates": [day.isoformat() for day in dates] if dates else None,
        }

    def run(self, requirements, **kwargs):
        start = time.perf_counter()
        destination = requirements.get("destination") or ""
        dates = _trip_dates(requirements)
        place, at = _place(requirements)

        sources = [
            ("Open-Meteo", at and dates and (lambda: _for_dates(at, *dates))),
            ("OpenWeather",
             OPENWEATHER_API_KEY and (lambda: _today(at, destination))),
            ("LLM", lambda: _estimate(place, dates)),
        ]
        for source, ask in sources:
            if not ask:
                continue
            try:
                report = ask()
            except Exception as exc:
                # Only the type: the message can hold the address and key.
                logger.warning("%s failed: %s", source, type(exc).__name__)
                continue
            report = report and validate_weather(
                {**report, "destination": destination, "place": place})
            if report:
                return ToolResponse(
                    success=True, tool_name="Weather Tool", source=source,
                    data=report, execution_time=time.perf_counter() - start,
                    metadata={"verified": source != "LLM"})
        return ToolResponse(
            success=False, tool_name="Weather Tool", source="none",
            execution_time=time.perf_counter() - start,
            error="No weather source answered")
