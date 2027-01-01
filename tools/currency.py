"""Prices from web pages, in rupees.

Models copy numbers reliably but convert them badly: "IDR 3,825,000" once came
back as 3,825,000 rupees. So they report the amount and currency as written,
and the conversion happens here.
"""

import re
import threading
import time

import requests

from config.logging_config import get_logger
from tools.cache import cache, make_key

logger = get_logger(__name__)

# Free and without a key, as long as the site links to them (the footer does).
# It changes once a day, and asks not to be called more than hourly.
_RATES_URL = "https://open.er-api.com/v6/latest/INR"
_RATES_TTL = 12 * 3600
_RETRY_SECONDS = 15 * 60

# Units of each currency one rupee buys, for when today's rates can't be had.
# From the same service, 31 December 2026.
PER_RUPEE = {
    "INR": 1,
    "AED": 0.039166, "AUD": 0.016479, "BDT": 1.337526, "BHD": 0.00401,
    "BRL": 0.060577, "BTN": 1, "CAD": 0.015402, "CHF": 0.00927,
    "CNY": 0.071309, "CZK": 0.24658, "DKK": 0.075255, "EGP": 0.570488,
    "EUR": 0.01007, "FJD": 0.02482, "GBP": 0.008403, "GEL": 0.027606,
    "HKD": 0.083699, "HUF": 3.660187, "IDR": 197.217104, "ILS": 0.035469,
    "ISK": 1.359671, "JOD": 0.007561, "JPY": 1.734472, "KES": 1.389538,
    "KHR": 43.592105, "KRW": 14.225133, "KWD": 0.003336, "KZT": 4.829601,
    "LAK": 240.068076, "LKR": 3.571396, "MAD": 0.109925, "MUR": 0.505561,
    "MVR": 0.16519, "MXN": 0.213489, "MYR": 0.044476, "NOK": 0.106871,
    "NPR": 1.6, "NZD": 0.019935, "OMR": 0.004101, "PHP": 0.685736,
    "PLN": 0.044718, "QAR": 0.03882, "RUB": 0.886128, "SAR": 0.039993,
    "SCR": 0.151518, "SEK": 0.113039, "SGD": 0.0139, "THB": 0.362901,
    "TRY": 0.552255, "TWD": 0.352976, "TZS": 30.031054, "USD": 0.010665,
    "UZS": 129.405563, "VND": 276.935355, "ZAR": 0.191591,
}


_lock = threading.Lock()
_rates, _rates_until = PER_RUPEE, 0.0


def _fetch():
    """Today's rates, or None if the reply can't be trusted."""
    response = requests.get(_RATES_URL, timeout=5)
    response.raise_for_status()
    reply = response.json()
    if reply.get("result") != "success" or reply.get("base_code") != "INR":
        return None
    found = {code: float(rate) for code, rate in reply["rates"].items()
             if float(rate) > 0}
    # A mix-up of units would make every price wrong, so better old than odd.
    if not 1 / 3 < found.get("USD", 0) / PER_RUPEE["USD"] < 3:
        return None
    return found


def rates():
    """Units of each currency one rupee buys, at most a day or so old."""
    global _rates, _rates_until
    with _lock:
        if time.time() < _rates_until:
            return _rates
        key = make_key("rates", {"base": "INR"})
        found, keep = cache.get(key), _RETRY_SECONDS
        if not found:
            try:
                found = _fetch()
            except Exception as exc:
                logger.warning("Exchange rates failed: %s", type(exc).__name__)
            if found:
                cache.set(key, found, _RATES_TTL)
        if found:
            keep = 3600
        _rates = {**PER_RUPEE, **(found or {}), "INR": 1}
        _rates_until = time.time() + keep
        return _rates


def first_number(value):
    """The first number in a price or rating; the lower end of a range."""
    if isinstance(value, (int, float)):
        return value
    found = re.search(r"\d[\d,]*(\.\d+)?", str(value or ""))
    return float(found.group().replace(",", "")) if found else 0


def is_in(value, text):
    """Whether a number really is somewhere in the text it was copied from."""
    number = first_number(value)
    return bool(number) and any(
        first_number(found) == number
        for found in re.findall(r"\d[\d,]*(?:\.\d+)?", text))


def in_rupees(rows, field, lowest, highest):
    """Convert `field` using each row's "currency".

    Rows are dropped when we don't know the currency, or when the result
    isn't between `lowest` and `highest`: a missing option is better than a
    price nobody would ever pay.
    """
    kept = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        currency = str(row.get("currency") or "").strip().upper()
        rate = 1 if currency == "INR" else rates().get(currency)
        price = round(first_number(row.get(field)) / rate) if rate else 0
        if lowest <= price <= highest:
            kept.append({**row, field: price})
        else:
            logger.warning("Dropped a price: %r %r", row.get(field), currency)
    return kept
