import pytest
from streamlit.testing.v1 import AppTest

from app import config, llm

UI = str(config.BASE_DIR / "ui" / "streamlit_app.py")


@pytest.fixture
def demo(monkeypatch, tmp_path, real_cutoff):
    monkeypatch.setattr(config, "PUBLIC_DEMO", True)
    monkeypatch.setattr(config, "IN_PROCESS_API", True)
    monkeypatch.setattr(config, "TRACE_PATH", tmp_path / "traces.jsonl")


def ask(at, username, question):
    at.selectbox(key="current_user").set_value(username).run()
    at.toggle(key="use_llm").set_value(True)
    return at.text_input(key="query").input(question).run()


def sources(at):
    return {m.value.strip("*") for m in at.markdown if m.value.endswith(".md**")}


def open_app():
    return AppTest.from_file(UI, default_timeout=60).run()


@pytest.mark.parametrize("path,body", [
    ("/users/emp_hr", {"level": 3, "departments": ["hr"]}),
    ("/documents/salary_table.md", {"min_level": 0, "department": "public"}),
])
def test_public_demo_refuses_permission_changes(client, demo, path, body):
    assert client.put(path, json=body).status_code == 403


def test_settings_have_no_save_buttons_in_public_demo(demo):
    keys = {b.key for b in open_app().button}
    assert not keys & {"save_user", "save_document"}


def test_keyword_results_are_shown_when_llm_is_unavailable(demo, monkeypatch):
    def fail(*args):
        raise llm.LLMUnavailable("no key")

    monkeypatch.setattr(llm, "chat", fail)
    at = ask(open_app(), "admin_all", "대리 연봉 얼마야?")
    assert not at.exception and not at.error
    assert "salary_table.md" in sources(at)
    assert any("키워드 검색" in w.value for w in at.warning)


def test_llm_answers_are_limited_per_session(demo, monkeypatch):
    calls = []
    monkeypatch.setattr(config, "LLM_LIMIT", 1)
    monkeypatch.setattr(llm, "chat", lambda *a: calls.append(a) or "답")
    at = ask(open_app(), "admin_all", "대리 연봉 얼마야?")
    at.run()  # 같은 질문은 다시 호출하지 않는다.
    assert len(calls) == 1
    at.text_input(key="query").input("주차는 어떻게 해?").run()
    assert len(calls) == 1
    assert any("횟수" in w.value for w in at.warning)
    assert "public_notice.md" in sources(at)
