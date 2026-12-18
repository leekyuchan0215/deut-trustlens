# TrustLens · SW QA 포트폴리오

[![Backend QA CI](https://github.com/leekyuchan0215/deut-trustlens/actions/workflows/backend-ci.yml/badge.svg?branch=refactor%2Fevidence-demo)](https://github.com/leekyuchan0215/deut-trustlens/actions/workflows/backend-ci.yml?query=branch%3Arefactor%2Fevidence-demo)

TrustLens는 GPT·Claude·Gemini 답변을 주장 단위로 나눠 독립 계산과 문서 근거로 검증하는 해커톤 팀 프로젝트입니다. 대회 이후에는 **잘못된 주장이 어떤 조건에서 검증을 통과하는지**에 초점을 맞춰 백엔드 테스트를 확대했습니다.

[테스트 결과](docs/qa/test-summary-report.md) · [결함 5건](docs/qa/defect-report.md) · [요구사항 추적표](docs/qa/rtm.md) · [로컬 테스트](#qa-실행)

| QA 지표 | 결과 |
|---|---|
| pytest 실행 항목 | 8개 → 78개 → **170개** · 최종 170 passed / 0 failed, 경고 2건 |
| 제품 결함 | 5건 발견·수정 및 회귀 확인 |
| 핵심 3개 모듈 구문·분기 커버리지 | 68% → **99.24%** · 약 31%p 개선 |
| 모듈별 최종 커버리지 | Deterministic Verification 99% · Hybrid Search 100% · Trust Score Calculator 100% |
| GitHub Actions | pytest 실행 및 선택 모듈 합산 95% 기준 검사 |

## 검증 방식과 시스템 구조

모델 간 답변이 일치해도 같은 계산 오류를 포함할 수 있습니다. 예를 들어 9007199254740992와 9007199254740993은 서로 다른 정수지만 기존 부동소수점 비교에서는 같은 값으로 처리됐습니다. [BUG-002](docs/qa/defect-report.md)의 회귀 테스트는 독립 계산과 AI 주장이 이처럼 다르면 반박으로 판정하는지 확인합니다.

```mermaid
flowchart LR
  UI[질문 입력 · 결과 조회] --> API[FastAPI]
  API --> A[모델별 답변과 주장 통합]
  A --> D[계산 · 논리 · 단위 검증]
  A --> H[키워드 · 벡터 검색과 근거 판정]
  D --> R[교차 검토와 위험 분석]
  H --> R
  R --> S[점수 · 최종 답변 저장]
  S --> UI
```

- **검색**은 키워드 60%와 벡터 유사도 40%를 합산하고 문서별 최상위 청크를 선택합니다.
- **Trust Score 2.0**은 근거 지지도 85%와 출처 품질 15%를 합산하고 모순·위험을 감점합니다. 지지·반박 판정이 전혀 없으면 평가 불가입니다. 평가 대상은 전체 추출 주장입니다.
- **기술 스택**은 Next.js 16·React 19·TypeScript·Tailwind CSS, Python 3.12·FastAPI·SQLAlchemy, SQLite 또는 PostgreSQL·pgvector입니다. QA에는 pytest, pytest-cov, coverage.py, GitHub Actions를 사용합니다.

[구조와 검색](docs/architecture.md) · [API](docs/api.md) · [점수 산식](docs/trust-score.md) · [개발 환경](docs/development.md) · [대회 이후 개선 이력](docs/refactoring-report.md#phase-2)

## 서비스 화면과 작업 범위

[해커톤 팀 기록](docs/archive/team-tasks.md)은 네 명의 분담을 설명합니다. 아래 이미지는 대회 당시 화면으로 현재 Demo의 예시와 점수 표시가 다릅니다. 이후 코드와 테스트 작성에 AI 도구를 활용했고 프로젝트 소유자는 테스트를 실행하고 실패 결과·커버리지·CI 기록을 확인했습니다. 팀 구현을 개인 단독 성과로 집계하지 않았습니다.

| 질문 입력 | 결과 요약 |
|---|---|
| ![대회 당시 입력](assets/UI/01-home.png) | ![대회 당시 결과](assets/UI/04-result_summary.png) |

## QA 전략과 산출물

초기 실패 2건은 Demo 입력 제한과 SQLite 환경에 맞지 않는 테스트 조건으로 분류했습니다. 이후 경계값·예외·판정 조합을 확장해 78건 중 5건에서 제품 결함을 재현했습니다. 수정 후 78건을 모두 통과했고, 커버리지에서 확인한 미실행 경로를 중심으로 92건을 추가했습니다.

| 문서 | 확인할 내용 |
|---|---|
| [테스트 계획](docs/qa/test-plan.md) | 수행 후 재구성한 위험 순서, 환경과 완료 기준 |
| [테스트 케이스](docs/qa/test-cases.md) | 73개 함수에서 수집된 170건의 입력·기대 결과와 코드 위치 |
| [요구사항 추적표](docs/qa/rtm.md) | [요구사항 25개](docs/requirements.md) 중 부분 검증 15개, 미검증 10개 |
| [결함 보고서](docs/qa/defect-report.md) | 재현 조건부터 수정 코드와 회귀 함수까지 |
| [테스트 결과 보고서](docs/qa/test-summary-report.md) | 단계별 실측, CI와 로컬 결과, 미실행 분기와 경고 |

### GitHub Actions CI

[Backend QA CI](.github/workflows/backend-ci.yml)는 `main`과 `refactor/evidence-demo`로의 push 및 `main` 대상 pull request에서 실행됩니다. Ubuntu와 Python 3.12에서 Demo 전용 SQLite를 사용합니다. [실행 목록](https://github.com/leekyuchan0215/deut-trustlens/actions/workflows/backend-ci.yml)에서 실행별 HTML 커버리지와 JUnit XML 아티팩트를 보관 기간 30일 이내에 확인할 수 있습니다. 배지는 현재 작업 브랜치 `refactor/evidence-demo` 기준입니다.

## 키 없이 실행하기

Python 3.12와 Node.js 24, npm을 준비하세요. Windows PowerShell에서 **저장소 루트 기준**으로 두 터미널을 엽니다. 기본 설정은 SQLite Demo이며 `.env` 파일과 Docker가 필요 없습니다. 패키지 설치에는 네트워크가 필요합니다.

**1. 백엔드**

```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**2. 프론트엔드**

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

[홈](http://localhost:3000)에서 예시 질문을 선택하고 원문 또는 개선안을 확정하세요. [API 상태](http://127.0.0.1:8000/api/v1/health)와 [API 명세](http://127.0.0.1:8000/docs)도 확인할 수 있습니다. 종료는 각 터미널에서 Ctrl+C를 누릅니다. 재실행 시 각 폴더에서 마지막 명령만 실행합니다.

| Demo 질문 | 표시되는 기능 |
|---|---|
| 25 × 4는 얼마야? | 주장 통합과 독립 계산 |
| 12 + 8은 얼마인가요? | 답변 간 모순과 위험 |
| Python의 len 함수는 무엇을 반환하나요? | 키워드·벡터 결합 검색과 근거 판정 |
| 달빛 도서관의 이용 시간은? | 근거 부족과 평가 불가 |

## QA 실행

별도 PowerShell에서 저장소 루트부터 시작합니다. 위에서 만든 backend 가상환경을 사용합니다. 환경변수는 해당 터미널에만 적용하며 매번 임시 폴더에 새 SQLite 파일을 지정합니다.

```powershell
Set-Location backend
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt
$env:APP_ENV = "test"
$env:USE_MOCK = "true"
$qa = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$env:DATABASE_URL = "sqlite:///" + $qa.FullName.Replace('\', '/') + "/qa.sqlite3"
$env:COVERAGE_FILE = Join-Path $qa.FullName ".coverage"
& $python -m pytest --collect-only -q -p no:cacheprovider
& $python -m pytest -v -p no:cacheprovider `
  --cov=app.services.deterministic_verification `
  --cov=app.services.hybrid_search `
  --cov=app.services.trust_score_calculator `
  --cov-branch --cov-fail-under=95 --cov-report=term-missing
```

## 검증 한계와 개선 방향

Demo는 위 예시와 개선안을 지원하며 응답·검색 자료·의미 판정은 샘플, 임베딩은 토큰 해시를 사용합니다. 실제 외부 AI API, PostgreSQL·pgvector 통합과 웹 E2E는 검증하지 않았습니다. 향후 실제 검색 순위와 장애 복구를 통합 검증하고 API 테스트 간 공유 DB 의존성을 줄일 필요가 있습니다.

커버리지는 선택한 세 모듈에 한정됩니다. 점수 가중치와 등급은 프로젝트 설계값이며 최종 답변의 정확도나 사실일 확률을 나타내지 않습니다. 결과 화면에서 전체 주장과 최종 답변에 채택한 주장을 구별하는 안내가 필요합니다.

로컬 단일 서버용으로 인증과 사용자별 기록 분리가 없습니다. 민감한 질문 입력과 외부 공개를 피하세요.
