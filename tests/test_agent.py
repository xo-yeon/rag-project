import json

import pytest

from app import agent, config, llm, users

pytestmark = pytest.mark.usefixtures("real_cutoff")


@pytest.fixture(autouse=True)
def trace_file(tmp_path, monkeypatch):
    path = tmp_path / "traces.jsonl"
    monkeypatch.setattr(config, "TRACE_PATH", path)
    return path


@pytest.fixture
def fake_llm(monkeypatch):
    """프롬프트를 기록하고 정해 둔 답을 돌려주는 LLM."""
    calls = []
    replies = {"rewrite": "대한민국의 수도", "answer": "대리 연봉은 4,500만 원입니다."}

    def chat(system, prompt):
        kind = "rewrite" if system == agent.REWRITE_PROMPT else "answer"
        calls.append((kind, prompt))
        return replies[kind]

    monkeypatch.setattr(llm, "chat", chat)
    return calls, replies


def ask(username, question):
    return agent.ask(question, users.get_user(username))


def steps(result):
    return [t["step"] for t in result["trace"]]


def test_answers_from_retrieved_documents(fake_llm):
    calls, _ = fake_llm
    result = ask("admin_all", "대리 연봉 얼마야?")
    assert result["answer"] == "대리 연봉은 4,500만 원입니다."
    assert result["sources"][0]["source"] == "salary_table.md"
    assert steps(result) == ["retrieve", "generate"]
    assert "4,500만" in calls[0][1]


def test_forbidden_content_never_reaches_the_llm(fake_llm):
    calls, replies = fake_llm
    replies["rewrite"] = "대리 급여 테이블"
    ask("emp_hr", "대리 연봉 얼마야?")
    assert calls
    assert all("4,500만" not in prompt for _, prompt in calls)


def test_retries_once_then_gives_up_without_answering(fake_llm):
    calls, _ = fake_llm
    result = ask("admin_all", "대한민국의 수도는?")
    assert result["answer"] == agent.NOT_FOUND
    assert result["sources"] == []
    assert steps(result) == ["retrieve", "rewrite", "retrieve"]
    assert [kind for kind, _ in calls] == ["rewrite"]


def test_rewritten_question_can_recover_a_result(fake_llm):
    _, replies = fake_llm
    replies["rewrite"] = "대리 연봉 얼마야?"
    result = ask("admin_all", "대한민국의 수도는?")
    assert steps(result) == ["retrieve", "rewrite", "retrieve", "generate"]
    assert result["sources"][0]["source"] == "salary_table.md"


def test_each_question_is_traced(fake_llm, trace_file):
    ask("emp_hr", "재택근무 며칠 가능해?")
    record = json.loads(trace_file.read_text(encoding="utf-8").splitlines()[-1])
    assert record["username"] == "emp_hr"
    assert record["question"] == "재택근무 며칠 가능해?"
    assert "hr_rules.md" in record["sources"]
    assert all(step["ms"] >= 0 for step in record["steps"])


def test_ask_api(fake_llm, client, login):
    res = client.get("/ask", params={"q": "대리 연봉 얼마야?"}, headers=login("admin_all"))
    assert res.status_code == 200
    assert res.json()["answer"]
    assert client.get("/ask", params={"q": "연봉"}).status_code == 401


def test_ask_api_reports_unavailable_llm(client, login, monkeypatch):
    monkeypatch.setattr(config, "OLLAMA_URL", "http://127.0.0.1:1")
    res = client.get("/ask", params={"q": "대리 연봉 얼마야?"}, headers=login("admin_all"))
    assert res.status_code == 503
