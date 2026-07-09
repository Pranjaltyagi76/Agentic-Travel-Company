"""invoke_llm_json: re-prompt once on malformed output."""

from config.json_parser import invoke_llm_json


class _Resp:
    def __init__(self, content):
        self.content = content


class _FlakyLLM:
    """Returns junk on the first call, valid JSON on the second."""
    def __init__(self):
        self.calls = 0

    def invoke(self, prompt):
        self.calls += 1
        return _Resp("not json" if self.calls == 1 else '{"ok": true}')


class _AlwaysBad:
    def invoke(self, prompt):
        return _Resp("never json")


class _Raises:
    def invoke(self, prompt):
        raise RuntimeError("llm down")


def test_retry_recovers_on_second_attempt():
    llm = _FlakyLLM()
    assert invoke_llm_json(llm, "p", retries=1) == {"ok": True}
    assert llm.calls == 2


def test_returns_none_when_all_attempts_fail():
    assert invoke_llm_json(_AlwaysBad(), "p", retries=1) is None


def test_swallows_exceptions():
    assert invoke_llm_json(_Raises(), "p", retries=1) is None


def test_no_retry_when_first_is_valid():
    llm = _FlakyLLM()
    llm.calls = 1  # so next call returns valid
    assert invoke_llm_json(llm, "p", retries=0) == {"ok": True}
    assert llm.calls == 2
