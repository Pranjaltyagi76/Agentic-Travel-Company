"""Today's exchange rates, and the built-in ones behind them."""

from types import SimpleNamespace

import pytest

import tools.currency as currency
from config.database import SQLiteDatabase
from tools.cache import TTLCache


@pytest.fixture
def service(monkeypatch):
    state = SimpleNamespace(calls=0, reply={
        "result": "success", "base_code": "INR",
        "rates": {"INR": 1, "USD": 0.0125, "PKR": 3.0}})

    def get(url, timeout):
        state.calls += 1
        if state.reply is None:
            raise ConnectionError
        return SimpleNamespace(
            raise_for_status=lambda: None, json=lambda: state.reply)

    monkeypatch.setattr(currency.requests, "get", get)
    monkeypatch.setattr(currency, "cache", TTLCache(SQLiteDatabase(":memory:")))
    monkeypatch.setattr(currency, "_rates_until", 0)
    return state


def price(amount, code):
    rows = currency.in_rupees([{"p": amount, "currency": code}], "p", 1, 10**7)
    return rows[0]["p"] if rows else None


def test_todays_rates_are_used_and_asked_for_once(service, monkeypatch):
    assert price(100, "USD") == 8000
    assert price(3000, "PKR") == 1000       # not built in
    assert price(100, "EUR") == round(100 / currency.PER_RUPEE["EUR"])
    # Another server starting up finds them in the shared cache.
    monkeypatch.setattr(currency, "_rates_until", 0)
    assert price(100, "USD") == 8000
    assert service.calls == 1


def test_rupees_need_no_rates(service):
    assert price(5000, "INR") == 5000
    assert service.calls == 0


@pytest.mark.parametrize("reply", [
    None,
    {"result": "error"},
    {"result": "success", "base_code": "USD", "rates": {"USD": 1}},
    {"result": "success", "base_code": "INR", "rates": {"USD": 93.7}},
    {"result": "success", "base_code": "INR", "rates": {"USD": "soon"}},
])
def test_built_in_rates_when_the_service_cant_be_trusted(service, reply):
    service.reply = reply
    expected = round(100 / currency.PER_RUPEE["USD"])
    assert price(100, "USD") == price(100, "USD") == expected
    assert service.calls == 1               # not asked again straight away
