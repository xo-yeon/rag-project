import pytest

from app import config, rag


def sources(client, headers, q="대리 연봉"):
    res = client.get("/search", params={"q": q}, headers=headers)
    return {h["source"] for h in res.json()}


def test_users_are_listed_with_permissions(client):
    listed = {u["username"]: u for u in client.get("/users").json()}
    assert listed["mgr_finance"] == {
        "username": "mgr_finance", "level": 2, "role": "manager", "departments": ["finance"]
    }


def test_changing_user_permission_changes_results(client, login):
    headers = login("emp_hr")
    res = client.put("/users/emp_hr", json={"level": 3, "departments": ["hr"]})
    assert res.status_code == 200
    assert "salary_table.md" in sources(client, headers)


def test_documents_are_listed_with_permissions(client):
    listed = {d["source"]: d for d in client.get("/documents").json()}
    assert listed["salary_table.md"] == {
        "source": "salary_table.md", "min_level": 3, "department": "hr"
    }


def test_changing_document_permission_changes_results(own_index, client, login):
    headers = login("emp_hr")
    assert "salary_table.md" not in sources(client, headers)
    body = (config.DOCS_DIR / "salary_table.md").read_text(encoding="utf-8").split("---\n", 2)[2]

    res = client.put("/documents/salary_table.md", json={"min_level": 1, "department": "hr"})

    assert res.status_code == 200
    assert "salary_table.md" in sources(client, headers)
    saved = (config.DOCS_DIR / "salary_table.md").read_text(encoding="utf-8")
    assert saved == f"---\nmin_level: 1\ndepartment: hr\n---\n{body}"
    rag.ingest(config.DOCS_DIR)
    assert "salary_table.md" in sources(client, headers)


@pytest.mark.parametrize(
    "path,body,status",
    [
        ("/users/nobody", {"level": 1, "departments": []}, 404),
        ("/users/emp_hr", {"level": 9, "departments": []}, 422),
        ("/users/emp_hr", {"level": 1, "departments": ["sales"]}, 422),
        ("/documents/none.md", {"min_level": 1, "department": "hr"}, 404),
        ("/documents/salary_table.md", {"min_level": -1, "department": "hr"}, 422),
        ("/documents/salary_table.md", {"min_level": 1, "department": "sales"}, 422),
    ],
)
def test_invalid_settings_are_refused(client, path, body, status):
    assert client.put(path, json=body).status_code == status
