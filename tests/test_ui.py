import threading
import time

import pytest
import uvicorn
from streamlit.testing.v1 import AppTest

from app import config, users
from app.main import app

UI = str(config.BASE_DIR / "ui" / "streamlit_app.py")


@pytest.fixture
def api_url(monkeypatch):
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    url = f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    monkeypatch.setenv("API_URL", url)
    yield url
    server.should_exit = True
    thread.join()


def open_app():
    return AppTest.from_file(UI, default_timeout=60).run()


def switch(at, username):
    return at.selectbox(key="current_user").set_value(username).run()


def result_sources(at):
    return {m.value.strip("*") for m in at.markdown if m.value.endswith(".md**")}


def test_switching_user_reruns_the_same_question(api_url, real_cutoff):
    at = switch(open_app(), "admin_hr")
    at.text_input(key="query").input("대리 연봉 얼마야?").run()
    assert "salary_table.md" in result_sources(at)

    switch(at, "emp_hr")
    assert not result_sources(at)
    assert [i.value for i in at.info] == ["자료를 찾을 수 없습니다."]
    assert not at.slider
    assert not at.exception


def test_example_question_fills_the_search_box(api_url):
    at = switch(open_app(), "admin_all")
    at.button(key="example_0").click().run()
    assert at.text_input(key="query").value
    assert result_sources(at)


def test_user_permission_is_saved_from_settings(api_url):
    at = open_app()
    at.selectbox(key="edit_user").set_value("emp_hr").run()
    at.selectbox(key="user_level_emp_hr").set_value(3)
    at.multiselect(key="user_departments_emp_hr").set_value(["hr", "finance"])
    at.button(key="save_user").click().run()
    saved = users.get_user("emp_hr")
    assert (saved.level, saved.departments) == (3, ["hr", "finance"])


def test_document_permission_is_saved_from_settings(own_index, api_url):
    at = open_app()
    at.selectbox(key="edit_document").set_value("salary_table.md").run()
    at.selectbox(key="doc_level_salary_table.md").set_value(1)
    at.button(key="save_document").click().run()
    text = (config.DOCS_DIR / "salary_table.md").read_text(encoding="utf-8")
    assert "min_level: 1\n" in text


def button_labels(at):
    return {b.label for b in at.button}


def test_guest_screen_does_not_hint_at_restricted_documents(api_url):
    at = switch(open_app(), "admin_all")
    assert "투자 유치 계획 알려줘" in button_labels(at)

    switch(at, "guest_user")
    assert "주차는 어떻게 해?" in button_labels(at)
    assert not {"투자 유치 계획 알려줘", "대리 연봉 얼마야?"} & button_labels(at)


def test_llm_answer_is_shown_with_its_sources(api_url, real_cutoff, monkeypatch, tmp_path):
    from app import llm

    monkeypatch.setattr(config, "TRACE_PATH", tmp_path / "traces.jsonl")
    monkeypatch.setattr(llm, "chat", lambda system, prompt: "대리 연봉은 4,500만 원입니다.")
    at = switch(open_app(), "admin_all")
    at.toggle(key="use_llm").set_value(True)
    at.text_input(key="query").input("대리 연봉 얼마야?").run()
    assert "대리 연봉은 4,500만 원입니다." in [t.value for t in at.text]
    assert "salary_table.md" in result_sources(at)
    assert [e.label for e in at.expander] == ["처리 과정"]
