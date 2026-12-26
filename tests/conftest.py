import shutil

import pytest
from fastapi.testclient import TestClient

from app import config, rag, users
from app.main import app

ACCOUNTS = {
    "guest_user": (0, []),
    "emp_hr": (1, ["hr"]),
    "mgr_finance": (2, ["finance"]),
    "admin_hr": (3, ["hr"]),
    "emp_eng": (1, ["engineering"]),
    "admin_all": (3, ["hr", "finance", "engineering"]),
}


@pytest.fixture(scope="session")
def chroma_dir(tmp_path_factory):
    path = tmp_path_factory.mktemp("chroma")
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "CHROMA_DIR", path)
    rag.ingest(config.DOCS_DIR)
    mp.undo()
    return path


REAL_TOP_K, REAL_MIN_SCORE = config.TOP_K, config.MIN_SCORE


@pytest.fixture
def real_cutoff(monkeypatch):
    """실제 서비스의 결과 수와 유사도 기준을 적용한다."""
    monkeypatch.setattr(config, "TOP_K", REAL_TOP_K)
    monkeypatch.setattr(config, "MIN_SCORE", REAL_MIN_SCORE)


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch, chroma_dir):
    # 설정 API가 문서 파일을 고치므로 복사본을 사용한다.
    shutil.copytree(config.DOCS_DIR, tmp_path / "sample_docs")
    monkeypatch.setattr(config, "DOCS_DIR", tmp_path / "sample_docs")
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(config, "CHROMA_DIR", chroma_dir)
    # 권한 테스트는 유사도 기준과 무관하게 볼 수 있는 범위 전체를 확인한다.
    # 테스트는 실제 API 키로 외부 호출을 하지 않는다.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(config, "LLM_PROVIDER", None)
    monkeypatch.setattr(config, "PUBLIC_DEMO", False)
    monkeypatch.setattr(config, "TOP_K", 1000)
    monkeypatch.setattr(config, "MIN_SCORE", -1.0)
    users.init_db()
    for name, (level, departments) in ACCOUNTS.items():
        users.save_user(name, level, departments)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def login(client):
    def _login(username):
        res = client.post("/token", json={"username": username})
        assert res.status_code == 200, res.text
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    return _login


@pytest.fixture
def own_index(tmp_path, monkeypatch):
    """검색 인덱스를 바꾸는 테스트용 개별 Chroma."""
    monkeypatch.setattr(config, "CHROMA_DIR", tmp_path / "chroma")
    rag.ingest(config.DOCS_DIR)
