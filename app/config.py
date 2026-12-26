import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "data" / "docs"
CHROMA_DIR = BASE_DIR / "data" / "chroma"
DB_PATH = BASE_DIR / "data" / "users.db"
TRACE_PATH = BASE_DIR / "data" / "traces.jsonl"
EVAL_PATH = BASE_DIR / "data" / "eval.jsonl"

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:14b")
# 검색 결과가 없을 때 질문을 다시 써서 한 번 더 검색할지
REWRITE_ENABLED = os.getenv("REWRITE_ENABLED", "1") == "1"

# 개발용 기본값. 실제 환경에서는 반드시 JWT_SECRET 환경변수를 지정한다.
JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-secret-change-me-0123456789")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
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
