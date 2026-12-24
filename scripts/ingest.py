"""data/docs의 문서를 청킹해 Chroma에 다시 적재한다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, rag  # noqa: E402

print(f"{rag.ingest(config.DOCS_DIR)}개 청크를 적재했습니다.")
