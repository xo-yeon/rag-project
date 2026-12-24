import pytest

from app import config, rag, users

pytestmark = pytest.mark.usefixtures("real_cutoff")


def search(username, q):
    return rag.search(q, users.get_user(username))


@pytest.mark.parametrize("source,question", list(config.EXAMPLE_QUESTIONS.items()))
def test_example_questions_find_their_document(source, question):
    hits = search("admin_all", question)
    assert hits[0]["source"] == source


@pytest.mark.parametrize("question", ["재택", "주차", "급여", "연차 며칠이야?"])
def test_short_or_reworded_questions_still_match(question):
    assert search("admin_all", question)


@pytest.mark.parametrize(
    "question", ["대한민국의 수도는?", "비트코인 시세 알려줘", "날씨 어때?", "반려동물 데리고 출근해도 돼?"]
)
def test_unrelated_question_returns_nothing(question):
    assert search("admin_all", question) == []


@pytest.mark.parametrize(
    "username,question",
    [
        ("guest_user", "대리 연봉 얼마야?"),
        ("guest_user", "투자 유치 계획 알려줘"),
        ("emp_hr", "대리 연봉 얼마야?"),
        ("emp_hr", "출장 숙박비 한도는?"),
    ],
)
def test_forbidden_question_looks_like_missing_data(username, question):
    assert search(username, question) == []


def test_every_result_passes_the_threshold():
    hits = search("admin_all", "대리 연봉 얼마야?")
    assert hits
    assert all(h["score"] >= config.MIN_SCORE for h in hits)
    assert len(hits) <= config.TOP_K
