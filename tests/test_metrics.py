"""LLM usage tracker."""

from config.metrics import UsageTracker, INPUT_USD_PER_1M, OUTPUT_USD_PER_1M


class _Gen:
    def __init__(self, meta):
        self.message = type("M", (), {"usage_metadata": meta})()


class _Result:
    """Minimal LLMResult stand-in."""
    def __init__(self, llm_output=None, generations=None):
        self.llm_output = llm_output
        self.generations = generations or []


def test_counts_calls_and_tokens_from_llm_output():
    t = UsageTracker()
    t.on_llm_end(_Result(llm_output={"token_usage": {
        "prompt_tokens": 100, "completion_tokens": 40}}))
    t.on_llm_end(_Result(llm_output={"token_usage": {
        "prompt_tokens": 60, "completion_tokens": 20}}))
    snap = t.snapshot()
    assert snap["llm_calls"] == 2
    assert snap["input_tokens"] == 160
    assert snap["output_tokens"] == 60
    assert snap["total_tokens"] == 220


def test_falls_back_to_usage_metadata():
    t = UsageTracker()
    t.on_llm_end(_Result(generations=[[_Gen(
        {"input_tokens": 30, "output_tokens": 10})]]))
    snap = t.snapshot()
    assert snap["input_tokens"] == 30 and snap["output_tokens"] == 10


def test_cost_estimate():
    t = UsageTracker()
    t.on_llm_end(_Result(llm_output={"token_usage": {
        "prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}}))
    expected = round(INPUT_USD_PER_1M + OUTPUT_USD_PER_1M, 6)
    assert t.snapshot()["estimated_cost_usd"] == expected


def test_reset():
    t = UsageTracker()
    t.on_llm_end(_Result(llm_output={"token_usage": {
        "prompt_tokens": 5, "completion_tokens": 5}}))
    t.reset()
    assert t.snapshot() == {
        "llm_calls": 0, "input_tokens": 0, "output_tokens": 0,
        "total_tokens": 0, "estimated_cost_usd": 0.0,
    }
