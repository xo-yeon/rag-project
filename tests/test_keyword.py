import pytest

from app import embed, rag, users


def search(username, q):
    return rag.keyword_search(q, users.get_user(username))


def test_finds_documents_by_words():
    hits = search("admin_all", "대리 연봉 얼마야?")
    assert hits[0]["source"] == "salary_table.md"
    assert hits[0]["mode"] == "keyword"


@pytest.mark.parametrize("username", ["guest_user", "emp_hr", "mgr_finance", "emp_eng"])
def test_keyword_search_applies_permissions(username):
    user = users.get_user(username)
    for q in ["대리 연봉", "투자 유치 계획", "보안 사고", "주차"]:
        for hit in search(username, q):
            assert hit["min_level"] <= user.level
            assert hit["department"] in [*user.departments, "public"]


def test_unrelated_words_find_nothing():
    assert search("admin_all", "비트코인 시세") == []


def test_search_falls_back_to_keywords_when_embedding_fails(client, login, monkeypatch):
    def fail(*args):
        raise OSError("모델을 받을 수 없음")

    monkeypatch.setattr(embed, "embed", fail)
    res = client.get("/search", params={"q": "대리 연봉"}, headers=login("admin_all"))
    assert res.status_code == 200
    assert res.json()[0]["source"] == "salary_table.md"
    assert res.json()[0]["mode"] == "keyword"


def test_keyword_api(client, login):
    res = client.get("/keyword", params={"q": "주차"}, headers=login("guest_user"))
    assert res.json()[0]["source"] == "public_notice.md"
    assert client.get("/keyword", params={"q": "주차"}).status_code == 401
