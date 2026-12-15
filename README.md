# TrustLens

여러 AI 답변을 주장 단위로 나눠 **어떤 모델이 무엇을 말했고 어떤 근거가 지지하거나 반박하는지** 보여 주는 해커톤 프로젝트입니다. QA 포트폴리오 정리 과정에서 시연용 점수 보정과 브라우저의 고정 결과를 제거하고, 실제 계산과 모의 판단의 경계를 화면과 API에 표시했습니다.

[구조와 검증 흐름](docs/architecture.md) · [점수 산식](docs/trust-score.md) · [기능과 API](docs/api.md) · [개선 보고서](docs/REFACTORING_REPORT.md)

## 키 없이 시작하기

Python 3.12, Node.js 24, npm을 사용합니다. 패키지 설치에는 인터넷 연결이 필요합니다. 기본 Demo는 별도 설정 없이 로컬 SQLite 파일을 생성합니다. Windows PowerShell에서 저장소 루트 기준으로 터미널 두 개를 엽니다.

**터미널 1 · API**

```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**터미널 2 · 웹**

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

[홈](http://localhost:3000)에서 예시를 선택하고 질문 개선 창에서 원문 또는 제안된 문장을 확정합니다. [API 상태](http://127.0.0.1:8000/api/v1/health)와 [OpenAPI](http://127.0.0.1:8000/docs)도 확인할 수 있습니다. macOS와 Linux에서는 `python3.12 -m venv .venv`, `.venv/bin/python`과 `npm`을 사용합니다.

| 지원 질문 | 살펴볼 기능 |
|---|---|
| 25 × 4는 얼마야? | 모델별 답변과 독립 계산 |
| 12 + 8은 얼마인가요? | 서로 다른 답변의 주장 분리와 위험 표시 |
| Python의 len 함수는 무엇을 반환하나요? | 샘플 문서 검색, 근거 연결과 모의 Judge |
| 달빛 도서관의 이용 시간은? | 근거 부족과 평가 불가 |

Demo의 질문 구체화는 규칙 기반이며 모델 답변, 검색 자료와 의미 판단은 샘플입니다. 임의 질문으로 분석을 요청하면 422가 반환됩니다. 결과 탭에서 요약, 모델, 주장, 근거, 위험과 그래프를 조회합니다. 기록에서 검색·필터·정렬하거나 원본을 보존하며 재분석할 수 있습니다.

## PostgreSQL과 Real 모드

Docker Compose가 있다면 루트에서 `docker compose up --build`로 PostgreSQL 16과 pgvector, FastAPI, Next.js를 함께 구성합니다. 이 구성은 **Demo 전용**이며 백엔드 시작 시 Alembic을 적용합니다. 기존 볼륨과 포트 사용 여부를 먼저 확인하세요. 종료는 `docker compose down`입니다. 로컬 개발용 DB 설정만 포함하며 외부 노출용 구성이 아닙니다. 이번 작업에서는 Docker 실행을 확인하지 못했습니다.

Real은 로컬에서 `docker compose up -d postgres`로 DB만 시작하고 `backend/.env.example`을 `backend/.env`로 복사해 설정합니다. `DATABASE_URL`은 Compose 기본값 기준 `postgresql+psycopg://trustlens:trustlens@localhost:5432/trustlens`입니다. `USE_MOCK=false`와 아래 Provider 설정을 적용한 후 **backend 폴더에서** `.\.venv\Scripts\python.exe -m alembic upgrade head`를 실행하고 위 두 서버를 시작합니다. 실제 사용 시 질문과 문서가 외부 서비스로 전송되고 요금이 발생할 수 있습니다. 이번 개선에서는 외부 서비스를 호출하지 않았습니다.

| 설정 | 의미 |
|---|---|
| `USE_MOCK`, `DATABASE_URL` | 기본 true, `sqlite:///./demo.sqlite3`. Real에는 PostgreSQL 필요 |
| `OPENAI_API_KEY`, `TAVILY_API_KEY` | Real의 GPT·임베딩과 검색에 필요 |
| `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` | Claude, Gemini 직접 연결. 없으면 설정한 `OPENROUTER_API_KEY` 사용 가능 |
| `OPENAI_CHAT_MODEL`, `CLAUDE_MODEL`, `GEMINI_MODEL` | 계정에서 사용 가능한 모델명. OpenRouter는 `OPENROUTER_CLAUDE_MODEL`, `OPENROUTER_GEMINI_MODEL` |
| `JUDGE_PROVIDER`, `JUDGE_MODEL` | gpt, claude, gemini, openrouter 중 선택. 공란이면 GPT 우선 |
| `OPENAI_EMBEDDING_MODEL` | 1536차원 지원 필요. 기본 text-embedding-3-small |
| `PROVIDER_TIMEOUT_SECONDS`, `PROVIDER_MAX_RETRIES` | 요청당 기본 45초, 재시도 2회. 전체 분석 시간 제한과 다름 |
| `PIPELINE_FAST_MODE` | 기본 false. 검색 범위 축소와 최종 재검토 생략 |
| `FRONTEND_ORIGIN` | FastAPI가 허용하는 웹 출처. 기본 http://localhost:3000 |
| `API_INTERNAL_URL`, `NEXT_PUBLIC_API_BASE_URL` | 웹 서버의 API 전달 대상과 브라우저 직접 연결 주소. 기본은 로컬 8000번으로 프록시. 변경 후 웹 재빌드 |

## 구조와 점수

```text
frontend/app, components, hooks, lib   Next.js 16 · React 19 · TypeScript · Tailwind
            ↓ /api
backend/app/routers, schemas           FastAPI · Pydantic
backend/app/services, agents           분석, 검색, 판정, 점수, Provider 연동
backend/app/models, db                 SQLAlchemy · SQLite 또는 PostgreSQL + pgvector
backend/alembic, tests                 PostgreSQL 마이그레이션과 기존 pytest
docs, assets/UI                        현행 기술 문서, 대회 기록과 화면
```

질문 분석 → 독립 답변 → 주장 추출·통합 → 계산 또는 문서 검색 → 근거 선정·판정 → 교차 검토·위험 분석 → 답변 구성과 점수 저장 순으로 처리합니다. Real의 문서 검색은 키워드와 벡터를 결합합니다. 검색 관련도만으로 지지 판정을 내리지 않습니다.

**Trust Score 2.0**은 근거 지지도 85%와 출처 품질 15%를 합산한 뒤 모순과 위험을 감점합니다. 모델 합의도는 참고 정보입니다. 지지·모순 판정이 전혀 없으면 평가 불가로 표시합니다. 이 지표는 사실일 확률을 의미하지 않습니다.

## 화면과 기여

아래는 **대회 당시 구버전**입니다. 현재 예시, 배너, 점수 표시와 다릅니다.

![대회 당시 질문 입력](assets/UI/01-home.png)
![대회 당시 결과 요약](assets/UI/04-result_summary.png)

[당시 팀 문서](docs/TEAM_TASKS.md)는 4인의 역할을 공통 화면·입력, 결과·기록, API·DB, AI 검증·통합으로 나눕니다. 개인별 실제 구현 범위는 별도 확인이 필요합니다. 이번 Codex 작업은 [개선 보고서](docs/REFACTORING_REPORT.md)에 분리했습니다.

## 알려진 한계

인증과 사용자별 기록 격리가 없는 로컬 연구용 서비스입니다. 민감한 질문을 입력하거나 서버를 인터넷에 공개하지 마세요. 서버 재시작 시 진행 중인 작업을 자동 복구하지 않습니다. 기본 Demo에는 벡터 검색과 실제 AI 추론이 없습니다. 기존 테스트 중 두 항목이 SQLite 및 제한된 데모 질문 정책과 맞지 않습니다. 세부 결과와 미확인 범위는 보고서에 기록했습니다.
