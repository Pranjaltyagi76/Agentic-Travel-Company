"""LLM usage/cost tracking.

A single UsageTracker is attached to the shared ChatGroq instance as a
callback, so every llm.invoke across all agents/tools (including the parallel
research fan-out) is counted centrally and thread-safely. The frontend resets
it before a run and reads a snapshot after.
"""

import threading

from langchain_core.callbacks import BaseCallbackHandler


# Approx Groq list pricing, USD per 1M tokens as (input, output). Only used for
# the "estimated cost" display; check console.groq.com for current prices.
PRICES_USD_PER_1M = {
    "openai/gpt-oss-120b": (0.33, 0.71),
    "openai/gpt-oss-20b": (0.17, 0.36),
    "@cf/openai/gpt-oss-120b": (0.35, 0.75),
    "@cf/openai/gpt-oss-20b": (0.20, 0.30),
}

# Unknown models are costed at the higher rate rather than shown as free.
DEFAULT_PRICE = max(PRICES_USD_PER_1M.values())


class UsageTracker(BaseCallbackHandler):

    def __init__(self):
        self._lock = threading.Lock()
        self.reset()

    def reset(self):
        with self._lock:
            self.llm_calls = 0
            self.input_tokens = 0
            self.output_tokens = 0
            self._cost_usd = 0.0

    def on_llm_end(self, response, **kwargs):
        prompt_tokens, completion_tokens = _extract_tokens(response)
        model = (getattr(response, "llm_output", None) or {}).get("model_name")
        input_price, output_price = PRICES_USD_PER_1M.get(model, DEFAULT_PRICE)
        with self._lock:
            self.llm_calls += 1
            self.input_tokens += prompt_tokens
            self.output_tokens += completion_tokens
            self._cost_usd += (
                prompt_tokens * input_price + completion_tokens * output_price
            ) / 1_000_000

    @property
    def total_tokens(self):
        return self.input_tokens + self.output_tokens

    def estimated_cost_usd(self):
        return round(self._cost_usd, 6)

    def snapshot(self):
        with self._lock:
            return {
                "llm_calls": self.llm_calls,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_tokens": self.total_tokens,
                "estimated_cost_usd": self.estimated_cost_usd(),
            }


# Called with (model, whether it worked, tokens) after every AI call.
call_listeners = []


class ModelMeter(BaseCallbackHandler):
    """Attached to one model, to tell providers apart and notice failures."""

    def __init__(self, model):
        self.model = model

    def _tell(self, ok, tokens):
        for listener in call_listeners:
            listener(self.model, ok, tokens)

    def on_llm_end(self, response, **kwargs):
        self._tell(True, sum(_extract_tokens(response)))

    def on_llm_error(self, error, **kwargs):
        self._tell(False, 0)


def _extract_tokens(response):
    """Pull (prompt, completion) token counts from an LLMResult, robustly."""
    out = getattr(response, "llm_output", None) or {}
    usage = out.get("token_usage") or out.get("usage") or {}
    prompt = usage.get("prompt_tokens", 0) or 0
    completion = usage.get("completion_tokens", 0) or 0

    if not (prompt or completion):
        # Fall back to per-generation message usage_metadata.
        try:
            for generations in response.generations:
                for gen in generations:
                    message = getattr(gen, "message", None)
                    meta = getattr(message, "usage_metadata", None) or {}
                    prompt += meta.get("input_tokens", 0) or 0
                    completion += meta.get("output_tokens", 0) or 0
        except Exception:
            pass

    return prompt, completion


# Process-wide singleton attached to the LLM in config/llm.py.
usage_tracker = UsageTracker()
