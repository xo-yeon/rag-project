import pytest

from app import rag, users

# (부서, 필요 등급)별 샘플 문서
DOCS = {
    ("public", 0): ["public_notice", "office_guide", "visitor_guide"],
    ("public", 1): ["it_guide", "security_rules"],
    ("public", 2): ["manager_guide", "business_plan"],
    ("public", 3): ["board_minutes", "crisis_plan"],
    ("hr", 1): ["hr_rules", "welfare_guide", "onboarding_guide"],
    ("hr", 2): ["performance_review", "hiring_guide"],
    ("hr", 3): ["salary_table", "disciplinary_records", "reorg_plan"],
    ("finance", 1): ["expense_rules", "purchase_guide"],
    ("finance", 2): ["finance_report", "budget_status"],
    ("finance", 3): ["investment_plan", "audit_report"],
    ("engineering", 1): ["engineering_guide", "coding_convention", "oncall_guide"],
    ("engineering", 2): ["security_incident", "architecture_overview"],
    ("engineering", 3): ["infra_access", "tech_roadmap"],
}
ACCOUNT_PERMISSIONS = {
    "guest_user": (0, []),
    "emp_hr": (1, ["hr"]),
    "mgr_finance": (2, ["finance"]),
    "admin_hr": (3, ["hr"]),
    "emp_eng": (1, ["engineering"]),
    "admin_all": (3, ["hr", "finance", "engineering"]),
}
VISIBLE = {
    username: {
        f"{name}.md"
        for (department, min_level), names in DOCS.items()
        if min_level <= level and department in [*departments, "public"]
        for name in names
    }
    for username, (level, departments) in ACCOUNT_PERMISSIONS.items()
}
PUBLIC = VISIBLE["guest_user"]


def search(client, headers, q="급여"):
    res = client.get("/search", params={"q": q}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


@pytest.mark.parametrize("username", VISIBLE)
def test_each_account_sees_exactly_its_documents(username):
    # API의 k 상한보다 문서가 많으므로 전체 범위는 search()로 확인한다.
    hits = rag.search("급여", users.get_user(username))
    assert {h["source"] for h in hits} == VISIBLE[username]


def test_restricted_chunks_do_not_consume_top_k(client, login, monkeypatch):
    monkeypatch.setattr(rag.config, "TOP_K", 3)
    hits = search(client, login("guest_user"), q="직급별 연봉과 성과급")
    assert len(hits) == 3
    assert {h["source"] for h in hits} <= PUBLIC


def test_most_relevant_allowed_chunk_comes_first(client, login):
    hits = search(client, login("admin_hr"), q="대리 연봉은 얼마야?")
    assert hits[0]["source"] == "salary_table.md"
    assert "4,500만" in hits[0]["text"]
    assert hits[0]["department"] == "hr"
    assert hits[0]["min_level"] == 3
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True)


def test_permission_change_applies_to_existing_token(client, login):
    headers = login("emp_hr")
    assert "salary_table.md" not in {h["source"] for h in search(client, headers)}
    users.save_user("emp_hr", 3, ["hr"])
    assert "salary_table.md" in {h["source"] for h in search(client, headers)}


@pytest.mark.parametrize("params", [{"q": ""}, {}])
def test_invalid_search_parameters(client, login, params):
    res = client.get("/search", params=params, headers=login("emp_hr"))
    assert res.status_code == 422


def test_reingest_does_not_duplicate_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr(rag.config, "CHROMA_DIR", tmp_path / "chroma")
    first = rag.ingest(rag.config.DOCS_DIR)
    assert rag.ingest(rag.config.DOCS_DIR) == first
    assert rag.collection().count() == first


def test_long_paragraph_is_split_without_losing_text():
    text = "가" * (rag.config.MAX_CHUNK_CHARS * 2 + 10)
    chunks = rag.chunk_text(text)
    assert max(map(len, chunks)) <= rag.config.MAX_CHUNK_CHARS
    assert "".join(chunks) == text


@pytest.mark.parametrize(
    "content",
    [
        "본문만 있음",
        "---\ndepartment: hr\n---\n본문",
        "---\nmin_level: 9\ndepartment: hr\n---\n본문",
        "---\nmin_level: 1\ndepartment: sales\n---\n본문",
    ],
    ids=["no-header", "no-level", "bad-level", "bad-department"],
)
def test_document_without_valid_permission_is_refused(tmp_path, monkeypatch, content):
    monkeypatch.setattr(rag.config, "CHROMA_DIR", tmp_path / "chroma")
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "bad.md").write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="bad.md"):
        rag.ingest(docs)
