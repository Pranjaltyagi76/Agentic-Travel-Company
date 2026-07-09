"""Primary model + fallback wiring."""

from langchain_core.runnables import RunnableWithFallbacks, RunnableLambda

from config.llm import llm
from config.json_parser import invoke_llm_json


def test_llm_is_wrapped_with_a_fallback():
    assert isinstance(llm, RunnableWithFallbacks)
    assert len(list(llm.fallbacks)) >= 1
    assert hasattr(llm, "invoke")


def test_invoke_llm_json_works_over_fallback_chain():
    class _Msg:
        content = '{"ok": true}'

    def _boom(_):
        raise RuntimeError("429 rate limit")

    chain = RunnableLambda(_boom).with_fallbacks(
        [RunnableLambda(lambda _: _Msg())]
    )

    # invoke_llm_json calls chain.invoke -> primary raises -> fallback returns
    assert invoke_llm_json(chain, "prompt", retries=0) == {"ok": True}
