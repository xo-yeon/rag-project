"""users 테이블을 만들고 샘플 계정을 입력한다(같은 계정은 덮어쓴다)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import users  # noqa: E402

ACCOUNTS = [
    ("guest_user", 0, []),
    ("emp_hr", 1, ["hr"]),
    ("mgr_finance", 2, ["finance"]),
    ("admin_hr", 3, ["hr"]),
    ("emp_eng", 1, ["engineering"]),
    ("admin_all", 3, ["hr", "finance", "engineering"]),
]

users.init_db()
for username, level, departments in ACCOUNTS:
    users.save_user(username, level, departments)
    print(f"{username}: level={level} departments={departments}")
