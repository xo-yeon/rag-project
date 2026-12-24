def examples(client, headers):
    res = client.get("/examples", headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


def test_guest_gets_only_public_questions(client, login):
    assert examples(client, login("guest_user")) == ["주차는 어떻게 해?"]


def test_questions_follow_user_permission(client, login):
    questions = examples(client, login("admin_hr"))
    assert "대리 연봉 얼마야?" in questions
    assert "투자 유치 계획 알려줘" not in questions


def test_questions_follow_document_permission(own_index, client, login):
    headers = login("admin_hr")
    client.put("/documents/salary_table.md", json={"min_level": 3, "department": "finance"})
    assert "대리 연봉 얼마야?" not in examples(client, headers)


def test_examples_require_token(client):
    assert client.get("/examples").status_code == 401
