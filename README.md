# TrustLens

GPT·Claude·Gemini의 답변을 주장 단위로 나누고, 각 주장을 어떤 근거가 지지하거나 반박하는지 보여 주는 해커톤 프로젝트입니다. 질문을 구체화하고 모델별 답변, 독립 계산, 문서 근거, 위험과 신뢰 지표를 비교할 수 있습니다.

[기능 요구사항](docs/requirements.md) · [구조와 검색](docs/architecture.md) · [API](docs/api.md) · [Trust Score 2.0](docs/trust-score.md) · [개발 환경](docs/development.md) · [개선 보고서](docs/refactoring-report.md#phase-2)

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

## 결과를 읽는 법

**Demo**는 위 예시와 그 개선안만 지원합니다. 모델 답변, 검색 문서, 의미 판단은 샘플이며 임베딩은 토큰 해시로 만듭니다. 코사인 유사도, 검색 순위, 결정적 검증, 점수 계산과 저장은 실제 코드가 수행합니다. 이 실행으로 의미 검색 품질이나 외부 모델 정확도를 판단할 수 없습니다.

**Real**은 PostgreSQL·pgvector와 외부 서비스 설정이 필요합니다. [설정과 실행 순서](docs/development.md#real)를 참고하세요. 이번 정비에서는 유료 API 호출, 실제 PostgreSQL 및 Docker 실행을 검증하지 않았습니다.

**Trust Score 2.0**은 근거 지지도 85%와 출처 품질 15%를 합산하고 모순·위험을 감점합니다. 지지나 모순 판정이 전혀 없으면 평가 불가입니다. 점수는 사실일 확률을 뜻하지 않습니다.

## 프로젝트 구성

- `frontend/` · Next.js 16, React 19, TypeScript, Tailwind CSS. 입력·진행·결과·기록 화면
- `backend/app/` · FastAPI, Pydantic, SQLAlchemy. 요청 접수, 분석, 검증, 결과 저장
- `backend/alembic/` · PostgreSQL 마이그레이션. `backend/tests/`에는 대회 당시 테스트를 보존했습니다.
- `docs/` · 현재 기술 문서와 개선 보고서. `docs/archive/`는 과거 자료입니다.

## 배경과 화면

[해커톤 팀 기록](docs/archive/team-tasks.md)에 따르면 네 명이 공통 화면·입력, 결과·기록, API·DB, AI 검증·통합을 분담했습니다. 개인별 구현 범위는 별도 확인이 필요합니다. 대회 이후 브라우저의 고정 결과와 발표용 점수 보정을 제거하고, 키 없는 검색과 중단 복구를 개선했습니다.

<details>
<summary>대회 당시 화면 보기 · 현재 예시와 점수 표시는 다릅니다</summary>

![대회 당시 질문 입력](assets/UI/01-home.png)
![대회 당시 결과 요약](assets/UI/04-result_summary.png)

</details>

로컬 단일 서버용으로 인증과 사용자별 기록 분리가 없습니다. 민감한 질문을 입력하거나 서버를 인터넷에 노출하지 마세요. 기존 테스트 결과와 남은 제약은 [개선 보고서](docs/refactoring-report.md#phase-2)에 정리했습니다.
