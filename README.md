# 권한 기반 RAG 검색 POC

선택한 사용자의 JWT를 발급받아, 그 사용자의 등급과 부서에 따라 검색되는 문서 청크가 달라지는 것을 검증합니다.
LLM 답변 생성은 없으며, 권한에 맞는 원문 청크를 반환합니다.

## 실행

Python 3.12 기준. 첫 실행 때 임베딩 모델(약 0.5GB)을 내려받습니다.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/seed_users.py
python scripts/ingest.py
uvicorn app.main:app                  # 터미널 1
streamlit run ui/streamlit_app.py     # 터미널 2
```

테스트: `pytest -q`

## 권한 규칙

청크는 `user.level >= min_level` 이고 `department`가 사용자의 부서 또는 `public`일 때만 검색됩니다.
조건은 Chroma 검색 쿼리에 함께 겁니다(`app/rag.py`의 `build_where`).

등급: guest(0) < employee(1) < manager(2) < admin(3)

## 시연

사이드바에서 사용자를 바꾸면 같은 질문이 그 사용자의 권한으로 다시 검색됩니다.
'설정' 탭에서 사용자 권한과 문서 권한을 바꿀 수 있습니다. 문서 권한은 문서 단위이며 `.md` 파일에도 저장됩니다.

| 계정 | 등급 | 부서 | 보이는 문서 |
|---|---|---|---|
| guest_user | 0 | - | public_notice, office_guide |
| emp_hr | 1 | hr | 공개 + hr_rules, welfare_guide |
| mgr_finance | 2 | finance | 공개 + expense_rules, finance_report |
| admin_hr | 3 | hr | 공개 + hr_rules, welfare_guide, performance_review, salary_table |
| emp_eng | 1 | engineering | 공개 + engineering_guide |
| admin_all | 3 | hr, finance, engineering | 전체 |

### 질문 예시

| 질문 | 답이 있는 문서 | 볼 수 있는 계정 |
|---|---|---|
| 주차는 어떻게 해? | public_notice | 전체 |
| 재택근무 며칠 가능해? | hr_rules | emp_hr, admin_hr, admin_all |
| 승진하려면 평가를 어떻게 받아야 해? | performance_review | admin_hr, admin_all |
| 대리 연봉 얼마야? | salary_table | admin_hr, admin_all |
| 출장 숙박비 한도는? | expense_rules | mgr_finance, admin_all |
| 투자 유치 계획 알려줘 | investment_plan | admin_all |
| 배포는 무슨 요일에 해? | engineering_guide | emp_eng, admin_all |
| 최근 보안 사고 있었어? | security_incident | admin_all |

API로 직접 호출:

```bash
TOKEN=$(curl -s -X POST localhost:8000/token -H 'Content-Type: application/json' \
  -d '{"username":"emp_hr"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s -G localhost:8000/search --data-urlencode 'q=급여' -H "Authorization: Bearer $TOKEN"
```

권한 변경(다시 로그인하지 않아도 바로 적용):

```bash
sqlite3 data/users.db "UPDATE users SET level=3 WHERE username='emp_hr'"
```

문서를 추가하려면 `data/docs/`에 아래 형식의 `.md`를 넣고 `python scripts/ingest.py`를 다시 실행합니다.
권한 표기가 없거나 잘못되면 적재가 거부됩니다.

```
---
min_level: 1
department: hr
---
본문
```

## POC의 한계

- `JWT_SECRET` 기본값은 개발용입니다. 실제 환경에서는 환경변수로 지정해야 합니다.
- **데모 전용입니다.** 비밀번호 확인이 없어 누구나 임의의 사용자 토큰을 발급받을 수 있고, 설정 API에도 접근 통제가 없습니다.
- 리프레시 토큰과 토큰 폐기 기능이 없습니다.
- HTTPS 없이 로컬에서만 실행하는 것을 전제로 합니다.
- 유사도 0.84(`config.MIN_SCORE`) 미만은 버리고, 남는 것이 없으면 "자료를 찾을 수 없습니다."를 보여줍니다. 샘플 문서 기준으로 맞춘 값이고 여유가 0.01 정도라, 표현에 따라 답이 있어도 못 찾거나 관련 없는 청크가 나올 수 있습니다.
