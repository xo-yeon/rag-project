from app import evaluate

CASES = [
    {"user": "a", "question": "q1", "expect": "salary_table.md"},
    {"user": "a", "question": "q2", "expect": "hr_rules.md"},
    {"user": "a", "question": "q3", "expect": None},
    {"user": "a", "question": "q4", "expect": None},
]
RESULTS = {"q1": ["salary_table.md"], "q2": ["x.md", "hr_rules.md"], "q3": [], "q4": ["x.md"]}


def test_scores_retrieval_and_refusal():
    report = evaluate.score(CASES, lambda case: RESULTS[case["question"]])
    assert report["top1"] == 0.5
    assert report["found"] == 1.0
    assert report["refused"] == 0.5
    assert [f["question"] for f in report["failures"]] == ["q2", "q4"]


def test_eval_set_points_at_real_documents():
    from app import rag

    known = {d["source"] for d in rag.list_documents()} | {None}
    cases = evaluate.load_cases()
    assert len(cases) >= 20
    assert {c["expect"] for c in cases} <= known


def test_no_permission_leak_over_eval_set(real_cutoff):
    assert evaluate.leaks(evaluate.load_cases()) == []
