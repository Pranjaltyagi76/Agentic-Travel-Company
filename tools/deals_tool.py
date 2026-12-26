"""Travel offers for a destination, each traced to the page it came from.

The model summarises web search results, but it also tends to invent coupon
codes and expiry dates. So every offer must name the result it came from, a
code or date is kept only if that page contains it, and offers that have
already ended are dropped. With nothing usable found, there are no offers:
an empty list is better than a made-up deal.
"""

import re
import time
from datetime import date

from config.json_parser import invoke_llm_json
from config.llm import llm_light as llm
from tools.base_tool import BaseTool, normalize
from tools.tavily_tools import TavilyTool
from tools.tool_response import ToolResponse
from tools.validation import validate_deals

_MAX_CHARS = 900

_DATE_FORMATS = ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %d, %Y",
                 "%b %d, %Y", "%d/%m/%Y")


def _prompt(destination, results):
    numbered = "\n\n".join(
        f"[{n}] {r.get('title', '')}\n{(r.get('content') or '')[:_MAX_CHARS]}"
        for n, r in enumerate(results, 1)
    )
    return f"""
You are a travel savings expert.
List travel offers for {destination} that the search results below describe.

Rules
- Use ONLY the search results. Never invent an offer, a code or a date.
- "source" is the number of the result the offer comes from.
- "coupon" is a promo code exactly as the result writes it, or "" if none.
- "expiry" is the end date exactly as the result writes it, or "".
- Return at most four offers. Return an empty list if there are none.

Return ONLY valid JSON.

Schema
{{
    "offers":[
        {{
            "source":1,
            "platform":"",
            "title":"",
            "coupon":"",
            "description":"",
            "expiry":""
        }}
    ]
}}

Search Results
{numbered}
"""


def _parse_date(text):
    for fmt in _DATE_FORMATS:
        try:
            return time.strptime(text.strip(), fmt)
        except ValueError:
            continue
    return None


def _contains(page, text):
    return bool(text) and normalize(text) in normalize(page)


def check_offers(raw_offers, results, today=None):
    """Keep offers that point at a real result; drop unsupported details."""
    today = today or date.today()
    if not isinstance(raw_offers, dict):
        return []
    kept = []
    for raw in raw_offers.get("offers") or []:
        if not isinstance(raw, dict):
            continue
        try:
            source = results[int(raw.get("source")) - 1]
        except (TypeError, ValueError, IndexError):
            continue
        url = source.get("url") or ""
        if not re.match(r"https?://", url):
            continue
        page = f"{source.get('title', '')} {source.get('content', '')}"

        offer = (validate_deals([raw]) or [None])[0]
        if not offer:
            continue
        coupon = offer["coupon"] if _contains(page, offer["coupon"]) else ""
        expiry = offer["expiry"] if _contains(page, offer["expiry"]) else ""
        ends = _parse_date(expiry) if expiry else None
        if ends and date(*ends[:3]) < today:
            continue
        kept.append({**offer, "coupon": coupon, "expiry": expiry, "url": url})
    return kept


class DealsTool(BaseTool):

    cache_ttl = 24 * 3600

    def cache_params(self, destination=None, **kwargs):
        return {"destination": normalize(destination)}

    def run(self, destination, **kwargs):
        start = time.perf_counter()

        def respond(offers, success=True, error=""):
            return ToolResponse(
                success=success,
                tool_name="Deals Tool",
                source="Tavily + LLM",
                data={"offers": offers},
                error=error,
                execution_time=time.perf_counter() - start,
                metadata={"verified": False},
            )

        search = TavilyTool().run(
            query=f"{destination} travel deals hotel offers coupon codes"
        )
        if not search.success:
            # Not cached, so the next trip tries again.
            return respond([], success=False, error=search.error)

        results = [
            r for r in (search.data or {}).get("results", [])
            if isinstance(r, dict) and r.get("url")
        ]
        if not results:
            return respond([])
        return respond(check_offers(
            invoke_llm_json(llm, _prompt(destination, results)), results))
