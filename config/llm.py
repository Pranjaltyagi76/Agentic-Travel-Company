"""Shared LLM clients (Groq, with Cloudflare behind it).

Two models, because Groq's free tier limits requests and tokens PER MODEL.
Splitting the work across both roughly doubles what one key can serve:

- `llm`        reasoning work: planning, budgeting, itinerary, critique.
- `llm_light`  extraction work: turning search results into structured JSON.

If one still fails after its own retries, the same model on Cloudflare takes
over when that is set up (see config/cloudflare.py), then Groq's other model.
So a rate limit or an outage at one provider doesn't take a run down.
"""

import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

from config import cloudflare
from config.metrics import ModelMeter, usage_tracker

load_dotenv()


MAIN_MODEL = os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
LIGHT_MODEL = os.getenv("GROQ_LIGHT_MODEL") or "openai/gpt-oss-20b"

# The Groq SDK waits out short rate limits (429) between these retries.
_MAX_RETRIES = 2
_TIMEOUT_SECONDS = 60


def _make(model):

    options = {}

    # gpt-oss models "think" before answering and bill for it. Low effort is
    # plenty for these prompts. Other models reject the parameter.
    if model.startswith("openai/gpt-oss"):
        options["reasoning_effort"] = "low"

    return ChatGroq(
        model=model,
        temperature=0,
        max_retries=_MAX_RETRIES,
        timeout=_TIMEOUT_SECONDS,
        groq_api_key=os.getenv("GROQ_API_KEY"),
        # Every prompt in this app asks for a JSON object, so have Groq
        # enforce it instead of spending a second call on malformed replies.
        model_kwargs={"response_format": {"type": "json_object"}},
        # Count every call/token centrally (thread-safe across parallel agents).
        callbacks=[usage_tracker, ModelMeter(f"groq/{model}")],
        **options,
    )


def _backup(model):
    made = cloudflare.make(
        model, callbacks=[usage_tracker, ModelMeter(f"cloudflare/{model}")])
    return [made] if made else []


_main = _make(MAIN_MODEL)
_light = _make(LIGHT_MODEL)

# The models Cloudflare has; GROQ_MODEL may name one it doesn't.
llm = _main.with_fallbacks([*_backup("openai/gpt-oss-120b"), _light])
llm_light = _light.with_fallbacks([*_backup("openai/gpt-oss-20b"), _main])
