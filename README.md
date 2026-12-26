# 권한별 청크 조회 RAG

같은 질문을 해도 **사용자의 등급과 부서에 따라 검색되는 문서가 달라지는** RAG 검색 POC입니다.
권한에 맞는 원문 청크를 보여주고, 원하면 LLM(로컬 Ollama 또는 Claude API)이 그 청크만 근거로 답합니다.
LLM에 연결할 수 없으면 같은 권한 조건의 키워드 검색 결과를 보여줍니다.

`FastAPI` · `Chroma` · `multilingual-e5-small` · `SQLite` · `JWT` · `Streamlit` · `LangGraph` · `Ollama` · `Claude API` · `Vercel`

"대리 연봉 얼마야?"를 두 사용자가 물었을 때의 실제 화면입니다.

| `admin_all` (admin) | `emp_hr` (employee) |
|---|---|
| ![급여 테이블이 검색된 화면](docs/images/search-admin.png) | ![자료를 찾을 수 없다고 나오는 화면](docs/images/search-employee.png) |

## 목차

1. [빠른 시작](#빠른-시작)
2. [핵심 원칙](#핵심-원칙)
3. [동작 흐름](#동작-흐름)
4. [권한 규칙](#권한-규칙)
5. [시연 순서](#시연-순서)
6. [샘플 데이터](#샘플-데이터)
7. [API](#api)
8. [LLM 답변, 트레이싱, 평가](#llm-답변-트레이싱-평가)
9. [Vercel 배포](#vercel-배포)
10. [POC의 한계](#poc의-한계)

## 빠른 시작

Python 3.12 기준입니다. 첫 실행 때 임베딩 모델(ONNX, 약 135MB)을 내려받습니다.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/seed_users.py   # 샘플 사용자 생성
python scripts/ingest.py       # 샘플 문서 적재
```

```bash
uvicorn app.main:app                 # 터미널 1: API 서버
streamlit run ui/streamlit_app.py    # 터미널 2: 화면 (http://localhost:8501)
```

테스트: `pip install -r requirements-dev.txt && pytest -q` (푸시와 PR마다 GitHub Actions에서도 실행됩니다. LLM은 가짜로 대체해 Ollama나 API 키 없이 돌아갑니다.)

## 핵심 원칙

> **토큰은 누구인지만 증명하고, 무엇을 볼 수 있는지는 매번 DB가 정한다.**

- **토큰에는 권한을 담지 않습니다.** JWT에는 사용자 ID(`sub`)와 만료 시각(`exp`)만 있습니다. DB에서 권한을 내리면 같은 토큰이라도 다음 요청부터 바로 적용됩니다.
- **검색하기 전에 거릅니다.** 권한 조건을 벡터 검색 쿼리에 함께 겁니다. 볼 수 없는 청크는 결과 후보에도 오르지 않습니다.
- **권한 표기가 없는 문서는 받지 않습니다.** 공개 문서로 간주하지 않고 적재를 거부합니다.
- **없는 것과 못 보는 것을 구분하지 않습니다.** 검색 화면은 두 경우 모두 "자료를 찾을 수 없습니다."라고 답합니다.

## 동작 흐름

```mermaid
sequenceDiagram
    participant U as 화면 (Streamlit)
    participant S as API (FastAPI)
    participant D as SQLite
    participant C as Chroma

    U->>S: POST /token (선택한 사용자)
    S-->>U: JWT (sub, exp)
    U->>S: GET /search?q=질문 + JWT
    S->>S: 서명과 만료 검증
    S->>D: 이 사용자의 현재 등급·부서는?
    D-->>S: level, departments
    S->>C: 질문 벡터 + 권한 조건으로 검색
    C-->>S: 볼 수 있는 청크만
    S-->>U: 유사도 0.84 이상인 청크 (최대 5개)
```

## 권한 규칙

청크는 아래 두 조건을 **모두** 만족할 때만 검색됩니다(`app/rag.py`의 `build_where`).

| 조건 | 내용 |
|---|---|
| 등급 | 사용자 등급 ≥ 문서의 `min_level` |
| 부서 | 문서의 `department`가 사용자의 부서이거나 `public` |

등급은 `guest(0) < employee(1) < manager(2) < admin(3)` 순서입니다.
두 조건은 따로 동작하므로, `admin`이어도 부서가 `hr`뿐이면 `finance` 문서는 볼 수 없습니다.

사용자 권한(SQLite)과 문서 권한(`.md` 파일과 Chroma)은 따로 관리합니다. 직원이 승진하면 사용자 한 명만, 문서를 더 제한하려면 문서 하나만 고치면 됩니다.

## 시연 순서

1. **사용자 바꾸기**: `admin_all`로 "대리 연봉 얼마야?"를 누른 뒤, 사이드바에서 `emp_hr`로 바꿉니다. 같은 질문이 다시 검색되고 결과가 사라집니다.
2. **문서 권한 바꾸기**: '설정' 탭에서 `salary_table.md`의 필요 등급을 `employee`로 저장하면 `emp_hr`에게도 급여 테이블이 나옵니다.
3. **사용자 권한 바꾸기**: 2번을 `admin`으로 되돌리고, `emp_hr`의 등급을 `admin`으로 올려도 같은 결과가 됩니다.
4. **되돌리기**: `emp_hr`를 `employee`로 저장합니다.

예시 질문 버튼도 권한을 따릅니다. 볼 수 없는 문서의 질문은 버튼으로 보이지 않습니다.

## 샘플 데이터

### 사용자

| 사용자 | 등급 | 부서 | 보이는 문서 |
|---|---|---|---|
| `guest_user` | guest | - | 3개 |
| `emp_hr` | employee | hr | 8개 |
| `mgr_finance` | manager | finance | 11개 |
| `admin_hr` | admin | hr | 17개 |
| `emp_eng` | employee | engineering | 8개 |
| `admin_all` | admin | hr, finance, engineering | 30개 (전체) |

### 문서 30개

| 부서 | guest | employee | manager | admin |
|---|---|---|---|---|
| public | public_notice<br>office_guide<br>visitor_guide | it_guide<br>security_rules | manager_guide<br>business_plan | board_minutes<br>crisis_plan |
| hr | | hr_rules<br>welfare_guide<br>onboarding_guide | performance_review<br>hiring_guide | salary_table<br>disciplinary_records<br>reorg_plan |
| finance | | expense_rules<br>purchase_guide | finance_report<br>budget_status | investment_plan<br>audit_report |
| engineering | | engineering_guide<br>coding_convention<br>oncall_guide | security_incident<br>architecture_overview | infra_access<br>tech_roadmap |

내용은 모두 시연용으로 지어낸 것입니다.

<details>
<summary><b>질문 예시 펼치기</b></summary>

| 질문 | 답이 있는 문서 | 볼 수 있는 사용자 |
|---|---|---|
| 주차는 어떻게 해? | public_notice | 전체 |
| VPN은 언제 써야 해? | it_guide | employee 이상 |
| 팀장 면담은 얼마나 자주 해? | manager_guide | manager 이상 |
| 재택근무 며칠 가능해? | hr_rules | emp_hr, admin_hr, admin_all |
| 승진하려면 평가를 어떻게 받아야 해? | performance_review | admin_hr, admin_all |
| 대리 연봉 얼마야? | salary_table | admin_hr, admin_all |
| 출장 숙박비 한도는? | expense_rules | mgr_finance, admin_all |
| 투자 유치 계획 알려줘 | investment_plan | admin_all |
| 배포는 무슨 요일에 해? | engineering_guide | emp_eng, admin_all |
| 온콜 수당 얼마야? | oncall_guide | emp_eng, admin_all |
| 최근 보안 사고 있었어? | security_incident | admin_all |

</details>

### 문서 추가하기

`data/docs/`에 아래 형식의 `.md`를 넣고 `python scripts/ingest.py`를 다시 실행합니다.

```
---
min_level: 1
department: hr
---
본문
```

부서는 `public`, `hr`, `finance`, `engineering` 중 하나입니다.

## API

| 메서드 | 경로 | 토큰 | 하는 일 |
|---|---|---|---|
| POST | `/token` | | 사용자 토큰 발급 |
| GET | `/me` | 필요 | 내 등급과 부서 |
| GET | `/search?q=` | 필요 | 권한에 맞는 청크 검색 |
| GET | `/keyword?q=` | 필요 | 권한에 맞는 키워드 검색 |
| GET | `/ask?q=` | 필요 | 검색 결과를 근거로 LLM 답변 |
| GET | `/examples` | 필요 | 권한에 맞는 예시 질문 |
| GET · PUT | `/users`, `/users/{username}` | | 사용자 권한 조회·변경 |
| GET · PUT | `/documents`, `/documents/{source}` | | 문서 권한 조회·변경 |

```bash
TOKEN=$(curl -s -X POST localhost:8000/token -H 'Content-Type: application/json' \
  -d '{"username":"emp_hr"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

curl -s -G localhost:8000/search --data-urlencode 'q=재택근무 며칠 가능해?' \
  -H "Authorization: Bearer $TOKEN"
```

## LLM 답변, 트레이싱, 평가

### LLM 답변 (LangGraph + Ollama / Claude)

```bash
ollama serve                 # 터미널 3
ollama pull qwen2.5:14b      # 처음 한 번. 다른 모델은 LLM_MODEL 환경변수로 지정
```

화면에서 'LLM 답변 생성'을 켜거나 `GET /ask?q=`를 호출합니다.

`ANTHROPIC_API_KEY` 환경변수가 있으면 Ollama 대신 Claude(`claude-haiku-5-5`)를 씁니다. `LLM_PROVIDER=ollama|claude`로 직접 고를 수도 있습니다.
`.env` 파일은 자동으로 읽지 않습니다. `ANTHROPIC_API_KEY=...` 형식으로 적고 `set -a; source .env; set +a` 후 실행합니다.

### 키워드 검색으로 대체

| 상황 | 화면 |
|---|---|
| LLM 호출 실패 | 키워드 검색 결과 |
| 임베딩·벡터 검색 실패 | 키워드 검색 결과 |

키워드 검색도 같은 권한 조건을 적용합니다. 맞는 문서가 없으면 "자료를 찾을 수 없습니다."를 보여줍니다.

```mermaid
flowchart LR
    R[권한 필터 검색] -->|결과 있음| G[LLM 답변]
    R -->|결과 없음, 첫 시도| W[질문 다시 쓰기] --> R
    R -->|결과 없음, 두 번째| N[자료를 찾을 수 없습니다]
```

### 트레이싱

질문마다 사용자, 참조 문서, 단계별 시간과 LLM 단계의 모델·토큰 수·프롬프트 버전을 `data/traces.jsonl`에 남기고 화면의 '처리 과정'에 보여줍니다.

### 평가

```bash
python scripts/eval.py                   # 현재 기준
python scripts/eval.py --min-score 0.82  # 기준을 바꿔 비교
```

`scripts/eval.py`는 검색만 평가합니다. LLM 답변까지 포함한 흐름 전체는 아래 명령으로 평가합니다.

```bash
python scripts/compare.py    # 모델 2종 × 재검색 켬/끔, ollama serve 필요
```

기준값 조정에 쓰지 않은 새 질문 30개의 결과입니다(2026-12-26, 전체 결과는 [docs/eval-results.md](docs/eval-results.md)).

| 설정 | 정답률 | 거절률 | 질문당 시간 |
|---|---|---|---|
| qwen2.5:14b, 재검색 켬 (기본) | 85% | 90% | 1.86초 |
| qwen2.5:14b, 재검색 끔 | 70% | 90% | 0.75초 |
| gemma3:12b, 재검색 켬 | 90% | 90% | 1.16초 |
| gemma3:12b, 재검색 끔 | 70% | 90% | 0.67초 |

- **재검색은 유지합니다.** 시간이 늘지만 새 질문의 정답률이 15~20%p 올랐고 거절률은 그대로였습니다.
- **모델은 우열을 가리기 어렵습니다.** 새 질문은 gemma3가 앞서지만, 조정에 쓴 질문까지 합치면 38개 중 qwen 35개, gemma3 34개로 한 문제 차이입니다. Claude(`claude-haiku-5-5`)는 아직 평가하지 않았습니다.

## Vercel 배포

배포 주소: https://rag-project-six-chi.vercel.app

배포한 화면에서 같은 질문("대리 연봉 얼마야?")을 두 사용자로 물은 결과입니다. 답변은 Claude(`claude-haiku-5-5`)가 만듭니다.

| `admin_all` (admin) | `emp_hr` (employee) |
|---|---|
| ![배포 화면: 급여 답변과 근거 청크](docs/images/deploy-admin.png) | ![배포 화면: 자료를 찾을 수 없다는 답변](docs/images/deploy-employee.png) |

진입점은 `server.py`입니다(Streamlit `st.App`). 별도 API 서버 없이 화면과 API가 한 프로세스에서 돕니다.

1. [vercel.com](https://vercel.com)에서 'Add New → Project'로 이 저장소를 가져옵니다.
2. 환경변수 `ANTHROPIC_API_KEY`와 `VERCEL_SUPPORT_LARGE_FUNCTIONS=1`을 등록하고 배포합니다. 키는 저장소에 넣지 않습니다.
   (의존성이 약 700MB라 기본 한도 500MB를 넘어서 Large Functions(베타)가 필요합니다.)
3. [Claude Console](https://platform.claude.com)에서 월 사용 한도를 정해 둡니다.

배포 환경에서는 다음이 달라집니다.

- 설정 탭은 **읽기 전용**입니다(변경 API는 403).
- 질문은 세션당 20개까지 LLM이 답합니다. 새로고침하면 다시 셉니다.
- 데이터는 `/tmp`에 만듭니다. 서버가 새로 뜨면 모델을 내려받고 문서를 다시 적재해 첫 화면이 느립니다.

로컬에서 같은 방식으로 띄워 보려면 `VERCEL=1 uvicorn server:app`을 실행합니다.

## POC의 한계

> ⚠️ **시연용입니다.** 비밀번호 확인이 없어 누구나 임의의 사용자를 고를 수 있습니다. 로컬에서는 설정 API와 설정 탭에도 접근 통제가 없습니다. 설정 탭에서는 모든 문서의 이름과 권한이 보입니다.

- `JWT_SECRET` 기본값은 개발용입니다. 실제 환경에서는 환경변수로 지정해야 합니다(Vercel에서는 지정하지 않으면 임의 값을 씁니다).
- 리프레시 토큰과 토큰 폐기 기능이 없습니다.
- 세션당 질문 제한은 새로고침으로 풀리므로 비용 상한은 Console의 사용 한도로 막아야 합니다.
- 유사도 기준 `0.84`(`app/config.py`의 `MIN_SCORE`)는 샘플 문서에 맞춘 값입니다. 여유가 0.01 정도라, 답이 있어도 못 찾거나 관련 없는 청크가 나올 수 있습니다.
