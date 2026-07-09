from dotenv import load_dotenv

import os

from langchain_groq import (
    ChatGroq
)

from config.metrics import (
    usage_tracker
)

load_dotenv()


# Primary model. max_retries lets the Groq SDK retry rate-limit (429) and
# transient errors with exponential backoff before we ever see a failure.
PRIMARY_MODEL = os.getenv(
    "GROQ_MODEL",
    "llama-3.3-70b-versatile"
)

# Smaller/cheaper model tried only if the primary fails after its retries.
FALLBACK_MODEL = os.getenv(
    "GROQ_FALLBACK_MODEL",
    "llama-3.1-8b-instant"
)

_MAX_RETRIES = 3


def _make(model):
    return ChatGroq(
        model=model,
        temperature=0,
        max_retries=_MAX_RETRIES,
        groq_api_key=os.getenv("GROQ_API_KEY"),
        # Count every call/token centrally (thread-safe across parallel agents).
        callbacks=[usage_tracker],
    )


_primary = _make(PRIMARY_MODEL)
_fallback = _make(FALLBACK_MODEL)

# If the primary model still fails after its own retries (e.g. sustained rate
# limiting or an outage), transparently fall back to the smaller model. The
# result is a Runnable, so llm.invoke(...) keeps working everywhere.
llm = _primary.with_fallbacks(
    [_fallback]
)
