import json

import pytest
import requests

from app import agent, config, llm, users

pytestmark = pytest.mark.usefixtures("real_cutoff")


@pytest.fixture(autouse=True)
def trace_file(tmp_path, monkeypatch):
    path = tmp_path / "traces.jsonl"
    monkeypatch.setattr(config, "TRACE_PATH", path)
    return path


@pytest.fixture
def ollama(monkeypatch):
    """Ollama HTTP 응답 대역."""

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": " 답 "}, "prompt_eval_count": 120, "eval_count": 8}

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: Response())


def test_reply_carries_token_usage(ollama):
    reply = llm.chat("규칙", "질문")
    assert reply == "답"
    assert (reply.input_tokens, reply.output_tokens) == (120, 8)


def test_llm_steps_record_model_tokens_and_prompt_version(ollama, trace_file):
    agent.ask("대리 연봉 얼마야?", users.get_user("admin_all"))
    record = json.loads(trace_file.read_text(encoding="utf-8"))
    retrieve, generate = record["steps"]
    assert "model" not in retrieve
    assert generate["model"] == config.LLM_MODEL
    assert generate["prompt_version"] == agent.prompt_version(agent.ANSWER_PROMPT)
    assert (generate["input_tokens"], generate["output_tokens"]) == (120, 8)
    assert "4,500만" not in trace_file.read_text(encoding="utf-8")


def test_prompt_version_changes_with_the_prompt():
    assert agent.prompt_version("a") != agent.prompt_version("b")
    assert agent.prompt_version("a") == agent.prompt_version("a")
