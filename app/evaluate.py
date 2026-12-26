"""평가 세트(data/eval.jsonl)로 검색 품질과 권한 누출을 측정한다."""
import json

from app import agent, config, rag
from app.users import User


def load_cases() -> list[dict]:
    lines = config.EVAL_PATH.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def user_for(case: dict) -> User:
    """설정 화면에서 바꾼 값과 무관하게 샘플 권한으로 평가한다."""
    return User(case["user"], *config.SAMPLE_USERS[case["user"]])


def search_sources(case: dict) -> list[str]:
    return [h["source"] for h in rag.search(case["question"], user_for(case))]


def score(cases: list[dict], sources_for) -> dict:
    """top1: 정답 문서가 1위, found: 결과에 포함, refused: 답이 없을 때 빈 결과."""
    top1, found, refused, failures = [], [], [], []
    for case in cases:
        sources = sources_for(case)
        if case["expect"] is None:
            refused.append(not sources)
            passed = not sources
        else:
            top1.append(sources[:1] == [case["expect"]])
            found.append(case["expect"] in sources)
            passed = top1[-1]
        if not passed:
            failures.append({**case, "got": sources})

    def ratio(results):
        return sum(results) / len(results) if results else 0.0

    return {"top1": ratio(top1), "found": ratio(found), "refused": ratio(refused), "failures": failures}


def leaks(cases: list[dict]) -> list[dict]:
    """검색 결과 중 그 사용자가 볼 수 없는 청크. 항상 비어 있어야 한다."""
    leaked = []
    for case in cases:
        user = user_for(case)
        for hit in rag.search(case["question"], user):
            allowed = hit["min_level"] <= user.level and hit["department"] in [
                *user.departments,
                config.PUBLIC_DEPARTMENT,
            ]
            if not allowed:
                leaked.append({**case, "source": hit["source"]})
    return leaked


def normalize(text: str) -> str:
    return text.replace(",", "").replace(" ", "")


def ask_agent(case: dict) -> dict:
    return agent.ask(case["question"], user_for(case))


def score_answers(cases: list[dict], ask) -> dict:
    """correct: 답에 정답 표현이 있음, refused: 답이 없을 때 거절, seconds: 질문당 평균 시간."""
    correct, refused, seconds, failures = [], [], [], []
    for case in cases:
        result = ask(case)
        answer = result["answer"]
        declined = agent.NOT_FOUND.rstrip(".") in answer
        if case["expect"] is None:
            refused.append(declined)
            passed = declined
        else:
            passed = not declined and any(normalize(a) in normalize(answer) for a in case["answer"])
            correct.append(passed)
        seconds.append(sum(step["ms"] for step in result["trace"]) / 1000)
        if not passed:
            failures.append({**case, "got": answer})

    def mean(values):
        return sum(values) / len(values) if values else 0.0

    return {
        "correct": mean(correct),
        "refused": mean(refused),
        "seconds": mean(seconds),
        "failures": failures,
    }
