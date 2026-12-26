"""users 테이블을 만들고 샘플 계정을 입력한다(같은 계정은 덮어쓴다)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, users  # noqa: E402

users.init_db()
for username, (level, departments) in config.SAMPLE_USERS.items():
    users.save_user(username, level, departments)
    print(f"{username}: level={level} departments={departments}")
