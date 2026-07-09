"""LLM usage/cost tracking.

A single UsageTracker is attached to the shared ChatGroq instance as a
callback, so every llm.invoke across all agents/tools (including the parallel
research fan-out) is counted centrally and thread-safely. The frontend resets
it before a run and reads a snapshot after.
"""

import threading

from langchain_core.callbacks import BaseCallbackHandler


# Approx Groq pricing for llama-3.3-70b-versatile (USD per 1M tokens).
# Adjust here if the model or pricing changes.
INPUT_USD_PER_1M = 0.59
OUTPUT_USD_PER_1M = 0.79


class UsageTracker(BaseCallbackHandler):

    def __init__(self):
        self._lock = threading.Lock()
        self.reset()

    def reset(self):
        with self._lock:
            self.llm_calls = 0
            self.input_tokens = 0
            self.output_tokens = 0

    def on_llm_end(self, response, **kwargs):
        prompt_tokens, completion_tokens = _extract_tokens(response)
        with self._lock:
            self.llm_calls += 1
            self.input_tokens += prompt_tokens
            self.output_tokens += completion_tokens

    @property
    def total_tokens(self):
        return self.input_tokens + self.output_tokens

    def estimated_cost_usd(self):
        return round(
            self.input_tokens / 1_000_000 * INPUT_USD_PER_1M
            + self.output_tokens / 1_000_000 * OUTPUT_USD_PER_1M,
            6
        )

    def snapshot(self):
        with self._lock:
            return {
                "llm_calls": self.llm_calls,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_tokens": self.total_tokens,
                "estimated_cost_usd": self.estimated_cost_usd(),
            }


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
