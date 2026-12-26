import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
# Vercel 함수는 /tmp에만 쓸 수 있다. VERCEL 환경변수는 Vercel이 자동으로 넣는다.
ON_VERCEL = bool(os.getenv("VERCEL"))
STORAGE_DIR = Path("/tmp/rag") if ON_VERCEL else BASE_DIR / "data"
if ON_VERCEL:
    os.environ.setdefault("HF_HOME", "/tmp/hf")

DOCS_DIR = BASE_DIR / "data" / "docs"
CHROMA_DIR = STORAGE_DIR / "chroma"
DB_PATH = STORAGE_DIR / "users.db"
TRACE_PATH = STORAGE_DIR / "traces.jsonl"
EVAL_PATH = BASE_DIR / "data" / "eval.jsonl"

# 공개 데모: 권한 변경을 막고 LLM 호출 횟수를 제한한다.
PUBLIC_DEMO = ON_VERCEL or os.getenv("PUBLIC_DEMO") == "1"
LLM_LIMIT = int(os.getenv("LLM_LIMIT", "20"))
# API 서버를 따로 띄우지 않고 화면 프로세스 안에서 호출한다(서버리스용).
IN_PROCESS_API = ON_VERCEL or os.getenv("IN_PROCESS_API") == "1"

# ANTHROPIC_API_KEY가 있으면 Claude, 없으면 로컬 Ollama를 쓴다.
LLM_PROVIDER = os.getenv("LLM_PROVIDER")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:14b")
# 검색 결과가 없을 때 질문을 다시 써서 한 번 더 검색할지
REWRITE_ENABLED = os.getenv("REWRITE_ENABLED", "1") == "1"

# 개발용 기본값. 실제 환경에서는 반드시 JWT_SECRET 환경변수를 지정한다.
JWT_SECRET = os.getenv("JWT_SECRET") or (
    secrets.token_urlsafe(32) if ON_VERCEL else "dev-only-secret-change-me-0123456789"
)
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

# multilingual-e5-small의 8비트 양자화 ONNX 버전(약 120MB)
EMBEDDING_MODEL = "Xenova/multilingual-e5-small"
EMBEDDING_FILE = "onnx/model_quantized.onnx"
COLLECTION = "documents"
MAX_CHUNK_CHARS = 400
TOP_K = 5
# 이 점수(cosine 유사도) 미만인 청크는 결과에서 뺀다.
# 샘플 문서와 e5-small로 측정해 정한 값이라, 모델이나 문서가 바뀌면 다시 맞춰야 한다.
MIN_SCORE = 0.84

# 화면에 보여줄 예시 질문. 해당 문서를 볼 수 있는 사용자에게만 내려준다.
EXAMPLE_QUESTIONS = {
    "public_notice.md": "주차는 어떻게 해?",
    "hr_rules.md": "재택근무 며칠 가능해?",
    "performance_review.md": "승진하려면 평가를 어떻게 받아야 해?",
    "salary_table.md": "대리 연봉 얼마야?",
    "expense_rules.md": "출장 숙박비 한도는?",
    "investment_plan.md": "투자 유치 계획 알려줘",
    "engineering_guide.md": "배포는 무슨 요일에 해?",
    "security_incident.md": "최근 보안 사고 있었어?",
    "it_guide.md": "VPN은 언제 써야 해?",
    "manager_guide.md": "팀장 면담은 얼마나 자주 해?",
    "oncall_guide.md": "온콜 수당 얼마야?",
}

# 샘플 사용자: 이름 → (등급, 부서). seed와 평가에서 함께 쓴다.
SAMPLE_USERS = {
    "guest_user": (0, []),
    "emp_hr": (1, ["hr"]),
    "mgr_finance": (2, ["finance"]),
    "admin_hr": (3, ["hr"]),
    "emp_eng": (1, ["engineering"]),
    "admin_all": (3, ["hr", "finance", "engineering"]),
}

ROLES = {0: "guest", 1: "employee", 2: "manager", 3: "admin"}
PUBLIC_DEPARTMENT = "public"
DEPARTMENTS = {PUBLIC_DEPARTMENT, "hr", "finance", "engineering"}
