"""서버리스처럼 빈 저장소에서 시작할 때 샘플 사용자와 검색 인덱스를 만든다."""
import logging
import threading

from app import config, rag, users

_lock = threading.Lock()


def ensure_data() -> None:
    with _lock:
        users.init_db()
        if not users.list_users():
            for username, (level, departments) in config.SAMPLE_USERS.items():
                users.save_user(username, level, departments)
        try:
            if rag.collection().count() == 0:
                rag.ingest(config.DOCS_DIR)
        except Exception:
            # 인덱스를 못 만들어도 키워드 검색은 동작한다.
            logging.exception("검색 인덱스를 만들지 못했습니다.")
