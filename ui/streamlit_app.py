import json
import os
import sys
from pathlib import Path

import requests
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
ROLES = {0: "guest", 1: "employee", 2: "manager", 3: "admin"}
DEPARTMENTS = ["public", "hr", "finance", "engineering"]
STYLE = Path(__file__).with_name("style.css")
HERO = """<div class="hero"><div class="orb"></div>
<h1>무엇을 찾아드릴까요?</h1><p>내 권한으로 볼 수 있는 문서에서 찾아드려요</p></div>"""

def request(method: str, path: str, **kwargs):
    if config.IN_PROCESS_API:
        from fastapi.testclient import TestClient

        from app.main import app

        return TestClient(app).request(method, path, **kwargs)
    try:
        return requests.request(method, API_URL + path, timeout=300, **kwargs)
    except requests.RequestException:
        st.error(f"API 서버에 연결할 수 없습니다: {API_URL}")
        st.stop()


def api(method: str, path: str, **kwargs):
    res = request(method, path, **kwargs)
    if res.status_code >= 400:
        st.error(f"요청에 실패했습니다 ({res.status_code}).")
        st.stop()
    return res.json()


def answer_for(username: str, query: str, auth: dict):
    """(답변 결과, 답변을 못 만든 이유)를 돌려준다."""
    # 권한이 바뀌면 예전 답변을 다시 보여주지 않도록 현재 권한을 키에 넣는다.
    permissions = [u for u in api("GET", "/users") if u["username"] == username]
    key = json.dumps([permissions, api("GET", "/documents"), query], ensure_ascii=False)
    answers = st.session_state.setdefault("answers", {})
    if key in answers:
        return answers[key], None
    if config.PUBLIC_DEMO and st.session_state.get("llm_calls", 0) >= config.LLM_LIMIT:
        return None, "limit"
    with st.spinner("답변을 만드는 중입니다"):
        res = request("GET", "/ask", params={"q": query}, headers=auth)
    if res.status_code == 503:
        return None, "unavailable"
    if res.status_code >= 400:
        st.error(f"요청에 실패했습니다 ({res.status_code}).")
        st.stop()
    st.session_state["llm_calls"] = st.session_state.get("llm_calls", 0) + 1
    answers[key] = res.json()
    return answers[key], None


def role_label(level: int) -> str:
    return f"{ROLES[level]} ({level})"


def search_tab(username: str):
    # 선택한 사용자의 JWT를 발급받아 조회한다.
    token = api("POST", "/token", json={"username": username})["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    examples = api("GET", "/examples", headers=auth)
    if examples:
        with st.container(horizontal=True, horizontal_alignment="center", key="examples"):
            for i, example in enumerate(examples):
                if st.button(example, key=f"example_{i}"):
                    st.session_state["query"] = example
    query = st.text_input(
        "질문", key="query", placeholder="궁금한 것을 입력하고 Enter", label_visibility="collapsed"
    )
    use_llm = st.toggle("LLM 답변 생성", key="use_llm")
    if not query.strip():
        return
    result, problem = answer_for(username, query, auth) if use_llm else (None, None)
    if result:
        hits = result["sources"]
        with st.container(key="hit_answer"):
            st.text(result["answer"])
        with st.expander("처리 과정"):
            for step in result["trace"]:
                line = f"{step['step']}  {step['ms']}ms  {step.get('detail', '')}"
                if "model" in step:
                    line += (
                        f"  {step['model']}  토큰 {step['input_tokens']}→{step['output_tokens']}"
                        f"  프롬프트 {step['prompt_version']}"
                    )
                st.text(line)
    else:
        # LLM을 쓸 수 없으면 키워드 검색, 횟수를 다 썼으면 일반 검색 결과를 보여준다.
        path = "/keyword" if problem == "unavailable" else "/search"
        hits = api("GET", path, params={"q": query}, headers=auth)
    if problem == "limit":
        st.warning(f"답변 생성 횟수({config.LLM_LIMIT}회)를 모두 사용해 검색 결과만 보여줍니다.")
    if problem == "unavailable":
        st.warning("LLM에 연결할 수 없어 키워드 검색 결과를 보여줍니다.")
    elif any(h.get("mode") == "keyword" for h in hits):
        st.warning("키워드 검색 결과입니다.")
    # 문서가 없는 경우와 권한이 없는 경우를 구분하지 않는다.
    if not hits and not result:
        st.info("자료를 찾을 수 없습니다.")
    for i, hit in enumerate(hits):
        keyword = hit.get("mode") == "keyword"
        with st.container(key=f"hit_{i}"):
            st.markdown(f"**{hit['source']}**")
            st.markdown(
                f":blue-badge[{hit['department']}] :violet-badge[{ROLES[hit['min_level']]} 이상] "
                + (
                    f":gray-badge[단어 일치 {hit['score']:.0%}]"
                    if keyword
                    else f":gray-badge[유사도 {hit['score']:.2f}]"
                )
            )
            st.text(hit["text"])


def settings_tab(users: dict):
    if config.PUBLIC_DEMO:
        st.info("공개 데모에서는 권한을 볼 수만 있고 바꿀 수 없습니다.")
    st.subheader("사용자 권한")
    name = st.selectbox("사용자", list(users), key="edit_user")
    user = users[name]
    level = st.selectbox(
        "등급", list(ROLES), index=user["level"], format_func=role_label, key=f"user_level_{name}"
    )
    departments = st.multiselect(
        "부서", DEPARTMENTS[1:], default=user["departments"], key=f"user_departments_{name}",
        placeholder="부서를 선택하세요"
    )
    if not config.PUBLIC_DEMO and st.button("사용자 권한 저장", key="save_user"):
        api("PUT", f"/users/{name}", json={"level": level, "departments": departments})
        st.session_state["saved"] = f"{name}의 권한을 저장했습니다."
        st.rerun()

    st.divider()
    st.subheader("문서 권한")
    documents = {d["source"]: d for d in api("GET", "/documents")}
    source = st.selectbox("문서", list(documents), key="edit_document")
    document = documents[source]
    min_level = st.selectbox(
        "필요 등급", list(ROLES), index=document["min_level"], format_func=role_label,
        key=f"doc_level_{source}",
    )
    department = st.selectbox(
        "부서", DEPARTMENTS, index=DEPARTMENTS.index(document["department"]),
        key=f"doc_department_{source}",
    )
    if not config.PUBLIC_DEMO and st.button("문서 권한 저장", key="save_document"):
        api("PUT", f"/documents/{source}", json={"min_level": min_level, "department": department})
        st.session_state["saved"] = f"{source}의 권한을 저장했습니다."
        st.rerun()
    st.dataframe(list(documents.values()), hide_index=True)


st.set_page_config(page_title="권한 기반 문서 검색")
st.html(f"<style>{STYLE.read_text(encoding='utf-8')}</style>")
st.html(HERO)
if config.IN_PROCESS_API:
    from app import bootstrap

    with st.spinner("처음 접속이라 검색을 준비하고 있습니다"):
        bootstrap.ensure_data()
users = {u["username"]: u for u in api("GET", "/users")}
if not users:
    st.warning("사용자가 없습니다. python scripts/seed_users.py를 실행하세요.")
    st.stop()

current = st.sidebar.selectbox("현재 사용자", list(users), key="current_user")
me = users[current]
st.sidebar.write(f"등급: {role_label(me['level'])}")
st.sidebar.write(f"부서: {', '.join(me['departments']) or '-'}")
if message := st.session_state.pop("saved", None):
    st.success(message)

search_page, settings_page = st.tabs(["검색", "설정"])
with search_page:
    search_tab(current)
with settings_page:
    settings_tab(users)
