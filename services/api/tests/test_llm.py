import pytest
from pydantic import BaseModel

from fakes import FakeLlm
from llm import LlmError, load_prompt


class Answer(BaseModel):
    score: float


def test_valid_json_parsed(tmp_path):
    llm = FakeLlm(['{"score": 7.5}'])
    assert llm.generate_json(tag="t", prompt="p", schema=Answer, debug_dir=tmp_path).score == 7.5


def test_bad_json_retries_once_with_error(tmp_path):
    llm = FakeLlm(["nope", '{"score": 3}'])
    assert llm.generate_json(tag="t", prompt="p", schema=Answer, debug_dir=tmp_path).score == 3
    assert len(llm.prompts) == 2
    assert "nope" not in llm.prompts[0] and "did not match" in llm.prompts[1]


def test_two_failures_raise(tmp_path):
    llm = FakeLlm(["nope", '{"wrong": 1}'])
    with pytest.raises(LlmError):
        llm.generate_json(tag="t", prompt="p", schema=Answer, debug_dir=tmp_path)


def test_service_exception_counts_as_failure(tmp_path):
    llm = FakeLlm([RuntimeError("503"), '{"score": 1}'])
    assert llm.generate_json(tag="t", prompt="p", schema=Answer, debug_dir=tmp_path).score == 1


def test_prompt_and_responses_saved(tmp_path):
    FakeLlm(["nope", '{"score": 3}']).generate_json(tag="judge-c1", prompt="hello", schema=Answer,
                                                     debug_dir=tmp_path)
    assert (tmp_path / "judge-c1.prompt.md").read_text(encoding="utf-8") == "hello"
    assert (tmp_path / "judge-c1.response.json").read_text(encoding="utf-8") == "nope"
    assert (tmp_path / "judge-c1.retry.response.json").read_text(encoding="utf-8") == '{"score": 3}'


def test_load_prompt_substitutes_and_keeps_json_braces(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, "PROMPTS", tmp_path)
    (tmp_path / "x.md").write_text('Length $user_length s. Example: {"a": 1}', encoding="utf-8")
    assert load_prompt("x", user_length=30) == 'Length 30 s. Example: {"a": 1}'
