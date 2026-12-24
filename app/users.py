import sqlite3
from contextlib import closing
from dataclasses import dataclass

from app import config


@dataclass(frozen=True)
class User:
    username: str
    level: int
    departments: list[str]


def _execute(sql: str, params: tuple = ()) -> list[tuple]:
    with closing(sqlite3.connect(config.DB_PATH)) as conn, conn:
        return conn.execute(sql, params).fetchall()


def init_db() -> None:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    _execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "username TEXT PRIMARY KEY, "
        "level INTEGER NOT NULL, departments TEXT NOT NULL)"
    )


def save_user(username: str, level: int, departments: list[str]) -> None:
    _execute(
        "INSERT OR REPLACE INTO users (username, level, departments) VALUES (?, ?, ?)",
        (username, level, ",".join(departments)),
    )


def _to_user(row: tuple) -> User:
    name, level, departments = row
    return User(name, level, [d for d in departments.split(",") if d])


def get_user(username: str) -> User | None:
    rows = _execute(
        "SELECT username, level, departments FROM users WHERE username = ?", (username,)
    )
    return _to_user(rows[0]) if rows else None


def list_users() -> list[User]:
    return [_to_user(r) for r in _execute("SELECT username, level, departments FROM users")]


def delete_user(username: str) -> None:
    _execute("DELETE FROM users WHERE username = ?", (username,))
