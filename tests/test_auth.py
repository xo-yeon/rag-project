from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import config, users


def token(secret=None, **overrides):
    claims = {"sub": "emp_hr", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, secret or config.JWT_SECRET, algorithm="HS256")


def bearer(value):
    return {"Authorization": f"Bearer {value}"}


def test_issued_token_identifies_selected_user(client, login):
    res = client.get("/me", headers=login("emp_hr"))
    assert res.json() == {"username": "emp_hr", "level": 1, "role": "employee", "departments": ["hr"]}


def test_token_carries_only_identity(client):
    res = client.post("/token", json={"username": "emp_hr"})
    claims = jwt.decode(res.json()["access_token"], config.JWT_SECRET, algorithms=["HS256"])
    assert set(claims) == {"sub", "exp"}


def test_token_is_not_issued_for_unknown_user(client):
    assert client.post("/token", json={"username": "nobody"}).status_code == 404


@pytest.mark.parametrize(
    "headers",
    [
        {},
        bearer("garbage"),
        bearer(token(secret="another-secret-that-is-32-bytes-long!!")),
        bearer(token(exp=datetime.now(timezone.utc) - timedelta(seconds=1))),
        bearer(token(exp=None)),
        bearer(token(sub=None)),
    ],
    ids=["missing", "garbage", "forged", "expired", "no-exp", "no-sub"],
)
@pytest.mark.parametrize("path", ["/me", "/search?q=급여"])
def test_invalid_token_is_rejected(client, path, headers):
    assert client.get(path, headers=headers).status_code == 401


def test_deleted_user_token_is_rejected(client, login):
    headers = login("emp_hr")
    users.delete_user("emp_hr")
    assert client.get("/search?q=급여", headers=headers).status_code == 401
