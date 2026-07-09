"""LLM JSON parsing helper."""

from config.json_parser import parse_llm_json


def test_plain_json():
    assert parse_llm_json('{"a": 1}') == {"a": 1}


def test_fenced_json_block():
    assert parse_llm_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_fenced_without_lang():
    assert parse_llm_json('```\n{"a": 1}\n```') == {"a": 1}


def test_invalid_returns_none():
    assert parse_llm_json("not json") is None
    assert parse_llm_json("") is None
    assert parse_llm_json(None) is None
