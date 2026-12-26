import pytest

from app import agent, config, evaluate, llm, users

CASES = [
    {"user": "a", "question": "q1", "expect": "d.md", "answer": ["4,500만"]},
    {"user": "a", "question": "q2", "expect": "d.md", "answer": ["주 2회", "2번"]},
    {"user": "a", "question": "q3", "expect": None},
    {"user": "a", "question": "q4", "expect": None},
]
ANSWERS = {"q1": "연봉은 4500만 원입니다.", "q2": agent.NOT_FOUND, "q3": agent.NOT_FOUND, "q4": "서울입니다."}


def test_scores_answers_refusals_and_time():
    def ask(case):
        return {"answer": ANSWERS[case["question"]], "sources": [], "trace": [{"ms": 100}, {"ms": 300}]}

    report = evaluate.score_answers(CASES, ask)
    assert report["correct"] == 0.5
    assert report["refused"] == 0.5
    assert report["seconds"] == pytest.approx(0.4)
    assert [f["question"] for f in report["failures"]] == ["q2", "q4"]


def test_eval_set_is_split_and_answers_exist_in_documents():
    cases = evaluate.load_cases()
    assert sum(c["set"] == "holdout" for c in cases) >= 20
    pairs = [(c["user"], c["question"]) for c in cases]
    assert len(pairs) == len(set(pairs))
    for case in cases:
        assert case["user"] in config.SAMPLE_USERS
        if case["expect"]:
            text = evaluate.normalize((config.DOCS_DIR / case["expect"]).read_text(encoding="utf-8"))
            assert any(evaluate.normalize(a) in text for a in case["answer"]), case["question"]


def test_rewrite_can_be_turned_off(real_cutoff, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "TRACE_PATH", tmp_path / "traces.jsonl")
    monkeypatch.setattr(config, "REWRITE_ENABLED", False)
    monkeypatch.setattr(llm, "chat", lambda *args: pytest.fail("LLM을 호출하면 안 된다"))
    result = agent.ask("대한민국의 수도는?", users.get_user("admin_all"))
    assert result["answer"] == agent.NOT_FOUND
    assert [t["step"] for t in result["trace"]] == ["retrieve"]
