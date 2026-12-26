import os

import anthropic
import requests

from app import config


class LLMUnavailable(Exception):
    pass


class Reply(str):
    """답변 문자열에 토큰 사용량을 함께 담는다."""

    def __new__(cls, text: str, input_tokens: int | None, output_tokens: int | None):
        reply = super().__new__(cls, text)
        reply.input_tokens, reply.output_tokens = input_tokens, output_tokens
        return reply


def provider() -> str:
    return config.LLM_PROVIDER or ("claude" if os.getenv("ANTHROPIC_API_KEY") else "ollama")


def model_name() -> str:
    return config.CLAUDE_MODEL if provider() == "claude" else config.LLM_MODEL


def chat(system: str, prompt: str) -> Reply:
    return _claude(system, prompt) if provider() == "claude" else _ollama(system, prompt)


def _claude(system: str, prompt: str) -> Reply:
    """권한 필터를 거친 청크와 질문이 Anthropic API로 전송된다."""
    try:
        response = anthropic.Anthropic(timeout=30.0).messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=4096,
            output_config={"effort": "low"},
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.AnthropicError as error:
        raise LLMUnavailable(str(error)) from error
    if response.stop_reason == "refusal":
        raise LLMUnavailable("모델이 답변을 거절했습니다.")
    text = "".join(b.text for b in response.content if b.type == "text")
    return Reply(text.strip(), response.usage.input_tokens, response.usage.output_tokens)


def _ollama(system: str, prompt: str) -> Reply:
    """로컬 Ollama 모델을 호출한다. 문서 내용이 외부로 나가지 않는다."""
    try:
        res = requests.post(
            f"{config.OLLAMA_URL}/api/chat",
            json={
                "model": config.LLM_MODEL,
                "stream": False,
                "options": {"temperature": 0},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=120,
        )
        res.raise_for_status()
    except requests.RequestException as error:
        raise LLMUnavailable(str(error)) from error
    body = res.json()
    return Reply(
        body["message"]["content"].strip(),
        body.get("prompt_eval_count"),
        body.get("eval_count"),
    )
