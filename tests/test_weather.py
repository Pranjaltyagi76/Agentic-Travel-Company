"""The weather for the days of a trip, and what happens when sources fail."""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

import tools.weather_tool as wt

DENPASAR = (-8.65, 115.22, 0, 0, 0, 0)


@pytest.fixture
def web(monkeypatch):
    """Fake weather services; records what was asked."""
    state = SimpleNamespace(calls=[], places=[], down=set(), rain=5, code=61)

    def get(url, params, timeout):
        state.calls.append((url, params))
        if url in state.down:
            raise ConnectionError("down, appid=secret")
        if url == wt._TODAY:
            body = {"main": {"temp": 28.6, "humidity": 70}, "wind": {"speed": 2},
                    "weather": [{"main": "Clouds"}]}
        else:
            n = (date.fromisoformat(params["end_date"])
                 - date.fromisoformat(params["start_date"])).days + 1
            body = {"daily": {
                "temperature_2m_max": [31.4] * n, "temperature_2m_min": [24.4] * n,
                # Rain every other day, starting on the first.
                "precipitation_sum": [state.rain * (i % 2 == 0) for i in range(n)],
                "weather_code": [state.code] * n}}
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: body)

    def find(query):
        state.places.append(query)
        return DENPASAR

    monkeypatch.setattr(wt.requests, "get", get)
    monkeypatch.setattr(wt, "find_place", find)
    monkeypatch.setattr(wt, "OPENWEATHER_API_KEY", "k")
    monkeypatch.setattr(wt, "invoke_llm_json", lambda llm, prompt: {
        "temperature": "30°C", "condition": "warm", "travel_advice": ""})
    return state


def trip(in_days, days=5, **more):
    leave = date.today() + timedelta(in_days)
    return {"destination": "Bali", "main_town": "Denpasar",
            "depart_date": leave.isoformat(), "days": days, **more}


def run(requirements):
    return wt.WeatherTool().run(requirements=requirements)


def test_a_trip_soon_gets_a_forecast_for_its_days(web):
    response = run(trip(3))
    report = response.data
    assert response.source == "Open-Meteo" and report["kind"] == "forecast"
    assert web.places == ["Denpasar, Bali"] and report["place"] == "Denpasar"
    [(url, asked)] = web.calls
    assert url == wt._FORECAST
    assert (asked["start_date"], asked["end_date"]) == (
        report["start"], report["end"])
    assert report["end"] == (date.today() + timedelta(7)).isoformat()
    assert report["temperature"] == "24 to 31°C"
    assert report["condition"] == "rain on 3 of 5 days"
    assert "umbrella" in report["travel_advice"]


def test_a_forecast_never_claims_days_it_doesnt_cover(web):
    report = run(trip(10, days=8)).data
    assert report["kind"] == "forecast"
    assert report["end"] == (date.today() + timedelta(14)).isoformat()
    # Only the first days of a long trip: past years say more.
    assert run(trip(13, days=10)).data["kind"] == "usual"


def test_a_later_trip_gets_the_same_dates_in_past_years(web):
    report = run(trip(90)).data
    assert report["kind"] == "usual" and report["years"] == 5
    assert report["condition"].startswith("rain on about")
    leave = date.fromisoformat(report["start"])
    starts = sorted(asked["start_date"] for _, asked in web.calls)
    assert len(set(starts)) == 5
    assert all(asked["end_date"] < date.today().isoformat()
               for _, asked in web.calls)
    assert starts[-1] == (
        wt._year_earlier(leave, leave.year - int(starts[-1][:4]))
        - timedelta(3)).isoformat()


def test_leap_day_and_trips_next_year(web):
    assert wt._year_earlier(date(2028, 2, 29), 1) == date(2027, 2, 28)
    assert run(trip(500)).data["kind"] == "usual"
    assert all(asked["end_date"] < date.today().isoformat()
               for _, asked in web.calls)


def test_dry_and_snowy_places(web):
    web.rain = 0
    assert run(trip(3)).data["condition"] == "dry"
    assert run(trip(90)).data["condition"] == "mostly dry"
    web.rain, web.code = 5, 73
    assert run(trip(3)).data["condition"] == "snow on 3 of 5 days"


def test_sources_take_over_from_each_other(web, caplog):
    web.down |= {wt._FORECAST, wt._PAST}
    response = run(trip(3))
    assert response.source == "OpenWeather" and response.data["kind"] == "now"
    # By position: "Manali" alone finds a suburb of Chennai.
    assert web.calls[-1][1]["lat"] == DENPASAR[0]
    web.down.add(wt._TODAY)
    response = run(trip(3))
    assert response.source == "LLM" and response.data["kind"] == "estimate"
    assert "secret" not in caplog.text


def test_too_few_past_years_are_not_an_average(web, monkeypatch):
    real, answered = wt._daily, []

    def flaky(url, *args):
        if len(answered) >= 2:
            raise ConnectionError
        answered.append(url)
        return real(url, *args)

    monkeypatch.setattr(wt, "_daily", flaky)
    assert run(trip(90)).source == "OpenWeather"


def test_without_dates_it_is_todays_weather(web):
    response = run({"destination": "Bali", "depart_date": ""})
    assert response.source == "OpenWeather" and response.data["kind"] == "now"


def test_an_unknown_town_falls_back_to_the_destination(web, monkeypatch):
    monkeypatch.setattr(
        wt, "find_place", lambda q: None if "," in q else DENPASAR)
    assert run(trip(3)).data["place"] == "Bali"


def test_no_weather_is_invented_when_everything_is_down(web, monkeypatch):
    from agents import weather_agent as agent
    web.down |= {wt._FORECAST, wt._PAST, wt._TODAY}
    monkeypatch.setattr(wt, "invoke_llm_json", lambda llm, prompt: None)
    monkeypatch.setattr(agent, "tool_weather_analysis", run)
    out = agent.weather_agent({"extracted_requirements": trip(3)})
    assert out["weather_report"] == {}


def test_dates_are_part_of_the_cache_key():
    key = wt.WeatherTool().cache_params
    assert key(trip(3)) != key(trip(4)) != key(trip(4, days=6))
