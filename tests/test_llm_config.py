"""Primary model + fallback wiring."""

from langchain_core.runnables import RunnableWithFallbacks, RunnableLambda

from config.llm import llm, llm_light
from config.json_parser import invoke_llm_json


def test_llm_is_wrapped_with_a_fallback():
    assert isinstance(llm, RunnableWithFallbacks)
    assert len(list(llm.fallbacks)) >= 1
    assert hasattr(llm, "invoke")


def test_each_model_falls_back_to_the_other():
    main, light = llm.runnable, llm_light.runnable
    assert main.model_name != light.model_name
    assert [f.model_name for f in llm.fallbacks] == [light.model_name]
    assert [f.model_name for f in llm_light.fallbacks] == [main.model_name]


def test_models_are_asked_for_json():
    for chain in (llm, llm_light):
        assert chain.runnable.model_kwargs["response_format"] == {
            "type": "json_object"}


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
