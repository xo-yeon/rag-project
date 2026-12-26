from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from app import agent, auth, config, llm, rag, users
from app.users import User

# 데모 전용: 비밀번호 확인과 설정 API의 접근 통제가 없다. 로컬에서만 실행한다.
app = FastAPI(title="권한 기반 RAG POC")

Level = Field(ge=min(config.ROLES), le=max(config.ROLES))
Department = Literal[tuple(sorted(config.DEPARTMENTS))]
UserDepartment = Literal[tuple(sorted(config.DEPARTMENTS - {config.PUBLIC_DEPARTMENT}))]


class TokenRequest(BaseModel):
    username: str


class UserPermission(BaseModel):
    level: int = Level
    departments: list[UserDepartment]


class DocumentPermission(BaseModel):
    min_level: int = Level
    department: Department


def describe(user: User) -> dict:
    return {
        "username": user.username,
        "level": user.level,
        "role": config.ROLES[user.level],
        "departments": user.departments,
    }


@app.post("/token")
def token(body: TokenRequest):
    if users.get_user(body.username) is None:
        raise HTTPException(404, "없는 사용자입니다.")
    return {"access_token": auth.create_token(body.username), "token_type": "bearer"}


@app.get("/me")
def me(user: User = Depends(auth.get_current_user)):
    return describe(user)


@app.get("/search")
def search(
    q: str = Query(min_length=1),
    user: User = Depends(auth.get_current_user),
):
    return rag.search(q, user)


@app.get("/ask")
def ask(q: str = Query(min_length=1), user: User = Depends(auth.get_current_user)):
    try:
        return agent.ask(q, user)
    except llm.LLMUnavailable:
        raise HTTPException(503, "LLM에 연결할 수 없습니다. ollama serve를 확인하세요.")


@app.get("/examples")
def examples(user: User = Depends(auth.get_current_user)):
    return rag.example_questions(user)


@app.get("/keyword")
def keyword(q: str = Query(min_length=1), user: User = Depends(auth.get_current_user)):
    return rag.keyword_search(q, user)


def require_editable():
    if config.PUBLIC_DEMO:
        raise HTTPException(403, "공개 데모에서는 권한을 바꿀 수 없습니다.")


@app.get("/users")
def list_users():
    return [describe(user) for user in users.list_users()]


@app.put("/users/{username}", dependencies=[Depends(require_editable)])
def update_user(username: str, body: UserPermission):
    if users.get_user(username) is None:
        raise HTTPException(404, "없는 사용자입니다.")
    users.save_user(username, body.level, body.departments)
    return describe(users.get_user(username))


@app.get("/documents")
def list_documents():
    return rag.list_documents()


@app.put("/documents/{source}", dependencies=[Depends(require_editable)])
def update_document(source: str, body: DocumentPermission):
    if not rag.set_document_permission(source, body.min_level, body.department):
        raise HTTPException(404, "없는 문서입니다.")
    return {"source": source, **body.model_dump()}
