import re
from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

from app import config
from app.users import User

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.DOTALL)


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    return SentenceTransformer(config.EMBEDDING_MODEL)


def _embed(texts: list[str], prefix: str) -> list[list[float]]:
    # e5 모델은 문서에 "passage: ", 질문에 "query: " 접두어가 필요하다.
    return _model().encode([prefix + t for t in texts], normalize_embeddings=True).tolist()


@lru_cache(maxsize=None)
def _client(path: str):
    return chromadb.PersistentClient(path=path, settings=Settings(anonymized_telemetry=False))


def collection():
    return _client(str(config.CHROMA_DIR)).get_or_create_collection(
        config.COLLECTION, configuration={"hnsw": {"space": "cosine"}}
    )


def chunk_text(text: str) -> list[str]:
    size = config.MAX_CHUNK_CHARS
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return [p[i : i + size] for p in paragraphs for i in range(0, len(p), size)]


def _parse_document(path: Path) -> tuple[dict, str]:
    """권한 표기가 없거나 잘못된 문서는 공개로 간주하지 않고 적재를 거부한다."""
    match = FRONT_MATTER.match(path.read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"{path.name}: front-matter가 없습니다.")
    header = dict(
        (key.strip(), value.strip())
        for key, _, value in (line.partition(":") for line in match[1].splitlines())
    )
    level, department = header.get("min_level"), header.get("department")
    if level not in {str(n) for n in config.ROLES}:
        raise ValueError(f"{path.name}: min_level이 잘못되었습니다: {level!r}")
    if department not in config.DEPARTMENTS:
        raise ValueError(f"{path.name}: department가 잘못되었습니다: {department!r}")
    return {"source": path.name, "min_level": int(level), "department": department}, match[2]


def ingest(docs_dir: Path) -> int:
    """컬렉션을 비우고 다시 적재한다. 적재한 청크 수를 반환한다."""
    ids, texts, metadatas = [], [], []
    for path in sorted(docs_dir.glob("*.md")):
        metadata, body = _parse_document(path)
        for index, chunk in enumerate(chunk_text(body)):
            ids.append(f"{path.name}:{index}")
            texts.append(chunk)
            metadatas.append(metadata)

    target = collection()
    existing = target.get(include=[])["ids"]
    if existing:
        target.delete(ids=existing)
    if ids:
        target.add(
            ids=ids, documents=texts, metadatas=metadatas, embeddings=_embed(texts, "passage: ")
        )
    return len(ids)


def list_documents() -> list[dict]:
    return [_parse_document(path)[0] for path in sorted(config.DOCS_DIR.glob("*.md"))]


def set_document_permission(source: str, min_level: int, department: str) -> bool:
    """문서 파일과 검색 인덱스의 권한을 함께 바꾼다. 문서가 없으면 False."""
    # 입력값으로 경로를 만들지 않고, 실제 문서 목록에서 찾는다.
    path = next((p for p in config.DOCS_DIR.glob("*.md") if p.name == source), None)
    if path is None:
        return False
    body = FRONT_MATTER.match(path.read_text(encoding="utf-8"))[2]
    path.write_text(
        f"---\nmin_level: {min_level}\ndepartment: {department}\n---\n{body}", encoding="utf-8"
    )
    target = collection()
    ids = target.get(where={"source": source}, include=[])["ids"]
    if ids:
        metadata = {"source": source, "min_level": min_level, "department": department}
        target.update(ids=ids, metadatas=[metadata] * len(ids))
    return True


def _allowed_departments(user: User) -> list[str]:
    return [*user.departments, config.PUBLIC_DEPARTMENT]


def example_questions(user: User) -> list[str]:
    visible = {
        d["source"]
        for d in list_documents()
        if d["min_level"] <= user.level and d["department"] in _allowed_departments(user)
    }
    return [q for source, q in config.EXAMPLE_QUESTIONS.items() if source in visible]


def build_where(user: User) -> dict:
    return {
        "$and": [
            {"min_level": {"$lte": user.level}},
            {"department": {"$in": _allowed_departments(user)}},
        ]
    }


def search(query: str, user: User) -> list[dict]:
    # 권한 조건은 검색 쿼리에 함께 건다(검색 후 필터링 아님).
    result = collection().query(
        query_embeddings=_embed([query], "query: "),
        n_results=config.TOP_K,
        where=build_where(user),
        include=["documents", "metadatas", "distances"],
    )
    return [
        {"text": text, **metadata, "score": round(1 - distance, 4)}
        for text, metadata, distance in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0]
        )
        if 1 - distance >= config.MIN_SCORE
    ]
