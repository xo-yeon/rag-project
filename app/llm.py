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


def chat(system: str, prompt: str) -> Reply:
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
