from types import SimpleNamespace

import anthropic
import pytest

from app import config, llm


@pytest.fixture
def claude(monkeypatch):
    """Anthropic 클라이언트 대역. 요청을 기록한다."""
    calls = []
    response = SimpleNamespace(
        stop_reason="end_turn",
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=" 주 2회입니다. "),
        ],
        usage=SimpleNamespace(input_tokens=30, output_tokens=7),
    )

    def create(**kwargs):
        calls.append(kwargs)
        if isinstance(response.stop_reason, Exception):
            raise response.stop_reason
        return response

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kwargs: client)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    return calls, response


def test_uses_local_model_without_api_key():
    assert llm.provider() == "ollama"
    assert llm.model_name() == config.LLM_MODEL


def test_uses_claude_when_api_key_is_set(claude):
    calls, _ = claude
    reply = llm.chat("규칙", "질문")
    assert reply == "주 2회입니다."
    assert (reply.input_tokens, reply.output_tokens) == (30, 7)
    assert llm.model_name() == "claude-haiku-5-5"
    assert calls[0]["model"] == "claude-haiku-5-5"
    assert calls[0]["system"] == "규칙"
    assert calls[0]["messages"] == [{"role": "user", "content": "질문"}]


@pytest.mark.parametrize("failure", ["refusal", anthropic.AnthropicError("boom")])
def test_failed_call_is_reported_as_unavailable(claude, failure):
    _, response = claude
    response.stop_reason = failure
    with pytest.raises(llm.LLMUnavailable):
        llm.chat("규칙", "질문")
