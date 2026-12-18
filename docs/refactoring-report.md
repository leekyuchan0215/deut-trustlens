# TrustLens 개선 보고서

[Phase 2 최종 정비](#phase-2) · [현재 실행 방법](../README.md)

> 아래 Phase 1은 당시 작업 기록이다. 현재 검색과 중단 복구 동작은 Phase 2를 참고한다.

# Phase 1

작업일 2026-12-15 · 기준 커밋 `66aeee6` · 로컬 브랜치 `refactor/evidence-demo`

## 1. Executive Summary

해커톤 시연 경로를 공통 백엔드 분석으로 통합했다. 산식과 근거가 연결되는지 검토할 수 있도록 발표용 보정을 제거했다. 로컬 SQLite Demo에서 실제 API 실행과 웹 빌드를 확인했다. PostgreSQL 운영 검증 및 외부 모델의 정확도 검증은 범위에 포함되지 않았다.

## 2. 기존 프로젝트 상태

기준 브랜치는 develop이고 시작 시 추적된 작업 변경은 없었다. Next.js 입력·진행·결과·기록 화면, FastAPI 라우터, PostgreSQL 마이그레이션, 실제 공급자와 에이전트가 구현돼 있었다. 브라우저 Mock Engine, DB에 샘플을 적재하는 Mock 파이프라인, 외부 AI 파이프라인은 서로 다른 결과 생성 경로였다. 초기 Compose는 DB만 실행했다.

## 3. 기존 기능 유지 현황

| 영역 | 현재 경로 | 확인 범위 |
|---|---|---|
| 입력·구체화·분석·진행 | frontend/app, backend/app/routers | 빌드 및 로컬 API |
| 다중 응답·주장 통합·계산 | services/pipeline.py, deterministic_verification.py | Demo 실제 실행 |
| 문서·근거·판정·위험 | services/verification.py, review.py | 샘플 문서, 키워드 검색, 모의 의미 판정과 규칙 처리 |
| 결과 탭·모델 비교·이력·재분석 | components/result, services/result_builder.py, history_service.py | 빌드, HTTP, 기존 흐름 테스트. 브라우저 조작 미확인 |
| GPT·Claude·Gemini·OpenRouter·Tavily·임베딩·벡터·Reflection | agents, services/llm, hybrid_search.py | 경로 보존과 앱 로드. 실서비스 미호출 |

경로의 services와 agents는 backend/app 아래, components는 frontend 아래다.

## 4. 발견된 결함 및 기술 부채

다음은 코드 경로를 확인해 수정한 대표 10건이다. 전체 결함 수 또는 독립적으로 재현·종료한 결함 건수로 해석할 수 없다.

| 기존 문제 | 변경 위치와 조치 |
|---|---|
| 프론트가 자체 결과와 서버 상태 생성 | frontend/lib/api.ts에서 HTTP로 통일 |
| 임의 질문에 무관한 시연 결과 가능 | services/demo.py에서 지원 범위 제한 |
| 무작위 대기 및 고정 잔여 시간 | services/pipeline_common.py에서 측정 시간만 기록 |
| Generous Mode와 고정 하한 | core/config.py, services/trust_score_calculator.py에서 제거 |
| 평가할 주장 없는 모델에 만점 | services/result_storage.py에서 평가 불가 처리 |
| Judge 실패 시 검색 순위로 지지 판정 | services/verification.py에서 ID·관계 확인 |
| 교차 검토 실패 시 합의 문구 생성 | services/review.py에서 실패 경로 명시 |
| 통합 실패 시 중복 주장 출처 유실 | services/pipeline.py에서 출처 합집합 사용 |
| 계산 근거가 전체 근거 목록에서 누락 | services/verification.py에서 계산과 문서 근거 결합 |
| 등급 색상 경계가 백엔드와 불일치 | frontend/lib/formatters.ts에서 55·35로 통일 |

## 5. 최종 시스템 아키텍처

웹 요청은 Next.js의 /api 프록시를 거쳐 FastAPI에 도착한다. 실행 모드를 저장한 뒤 BackgroundTasks에서 처리하고, 단계별 DB 상태를 다시 읽어 진행률과 결과를 제공한다. [상세 구조](architecture.md)를 참고한다.

## 6. 디렉터리 구조 변경사항

기존 routers, models, schemas, agents와 services/llm을 유지했다. services에 admission, demo, pipeline, verification, review, result_storage를 분리하고 db/local.py에 SQLite 호환 처리를 한정했다. 루트 main.py에서 정의되지 않은 이름을 실행하던 임시 내용을 로컬 Uvicorn 실행 진입점으로 교체했다. 권장 실행은 backend에서 직접 Uvicorn을 시작하는 방식이다.

## 7. AI 검증 파이프라인 개선

최대 12개 주장에 대해 출처를 정리한다. 검색어·URL·본문 해시와 임베딩 입력을 분석 내부에서 중복 제거한다. 검색 관련도와 지지 여부를 분리하고 Judge가 실제 근거 ID를 사용했는지 검사한다. 입력 문서의 지시를 따르지 않도록 services/llm/base.py에 공통 지침을 추가했다. 계산은 AST 해석을 유지하고 수식과 지수 범위를 제한했다.

## 8. Trust Score 알고리즘 개선

이전의 합의·논리·최신성 가점과 발표 보정을 없앴다. 핵심과 보조는 2 대 1, 지지와 출처는 85 대 15다. 미판정 주장은 분모에 포함되며 지지·모순 판정이 하나도 없으면 평가 불가다. 판정된 모순에는 점수가 부여되지 않고 별도 위험 감점이 가능하다. [계산식과 한계](trust-score.md)에 경계와 감점 규칙을 명시했다.

## 9. Mock 및 Demo Mode 개선

frontend/lib/constants.ts와 services/demo.py에 일치하는 예시 네 개를 제공한다. 모델별 샘플 답변이 다른 경우도 포함한다. 샘플에서 점수나 최종 결과를 읽지 않는다. Demo에서 외부 임베딩을 생략하며 의미 판정은 모의 결과라고 표시한다. Real 설정이 부족할 때 Demo로 전환하지 않는다.

## 10. 백엔드 개선사항

services/admission.py가 같은 모드·목적·문장의 활성 요청 중복을 단일 프로세스에서 막는다. core/errors.py와 main.py는 입력 오류 및 DB 오류를 일반화한다. 공급자 요청 시간과 재시도 범위를 제한하고 일부 SDK의 중첩 재시도를 해제했다. 조회 오류와 비동기 작업 실패는 [API 문서](api.md)에서 구분한다.

## 11. 프론트엔드 개선사항

기존 카드, 게이지, 그래프, 결과 탭과 화면 이동을 유지했다. AppShell은 health로 서버의 모드를 확인한다. 기록과 요약에 분석 당시 모드를 표시한다. ClaimsTab과 EvidenceTab에서 판정 사유와 근거 관계를 읽을 수 있다. 외부 글꼴 다운로드를 제거하고 시스템 글꼴로 대체했다. 글자 폭과 줄바꿈이 기존 화면과 다를 수 있다.

## 12. 데이터베이스 개선사항

PostgreSQL 모델과 기존 리비전을 유지했다. history_service.py에서 페이지별 반복 조회를 조인과 일괄 조회로 변경했다. 점수 필터에서 평가 불가를 제외한다. 새 분석은 기존 질문을 덮어쓰지 않는다. SQLite는 개발 데모 전용이며 벡터 확장 활성화 여부를 그대로 보고한다. 운영 데이터 삭제나 볼륨 초기화는 없었다.

## 13. 제거 및 통합한 코드

frontend/data/mockData.ts, frontend/lib/mockEngine.ts, services/mock_data_generator.py, mock_pipeline.py의 중복 결과 경로를 없앴다. 기존 real_pipeline.py의 계산·검색·에이전트 연결을 공통 모듈로 분리했다. 프론트엔드의 uuid 및 @types/uuid 직접 의존성을 제거했다. 이후 문서 정리에서 중복된 해커톤 설계서와 도구별 안내를 제거했다. [팀 기록](archive/team-tasks.md), [기존 테스트 학습 자료](archive/hackathon-notes.md)와 테스트 코드는 보존했다.

## 14. 개선 전후 정량 비교

Git 기준 파일과 현재 파일에서 backend/app 및 frontend 아래 .py, .ts, .tsx를 대상으로 공백·주석을 포함해 splitlines로 집계했다. 생성물, 루트 실행기, 마이그레이션, 테스트는 제외했다.

| 항목 | 이전 | 개선 후 |
|---|---:|---:|
| 소스 파일 | 112 | 114 |
| 소스 줄 | 13,533 | 10,342 |
| 최대 파일 줄 | 1,953 | 574 |
| 프론트 직접 런타임 의존성 | 6 | 5 |
| 프론트 직접 개발 의존성 | 9 | 8 |
| 백엔드 requirements 항목 | 17 | 17 |

최대 파일은 mockData.ts에서 lib/types.ts로 바뀌었다. 줄 수에는 포맷의 영향도 있다. 최종 문서 검색 Demo 1회의 created_at부터 completed_at까지 약 0.615초였다. 두 DB 시각을 기준으로 한 관찰로 화면 로딩 시간이나 평균값은 아니다. Demo 경로에 외부 API 호출은 없으며 호출 계측기는 설치하지 않았다. 이전 소요 시간, 동일 설정의 이전 린트 오류 수, 전체 결함 수, 성능 향상률과 정확도는 측정하지 않았다.

## 15. 빌드 및 실행 확인 결과

- Windows, Python 3.12.13, Node 24.12.0 환경에서 확인했다. 기본 Python은 LibreOffice 번들이었고 py 런처에는 등록된 인터프리터가 없었다. 문서의 표준 가상환경 설치 절차 대신 프로젝트 내부 전용 의존성 경로를 사용했다.
- npm 초기 설치 오류와 pip 설치 경로 권한 문제를 프로젝트 전용 캐시와 의존성 복사본으로 해결했다. 새 패키지 버전을 일괄 업그레이드하지 않고 설치된 직접 의존성 버전을 고정했다.
- SQLite에서 PostgreSQL 기본값 문법으로 테이블 생성이 실패해 db/local.py에서 함수 기본값 괄호와 JSON 캐스트를 조정했다. 글꼴 제거 뒤 남은 레이아웃 참조에 대한 TypeScript 오류도 수정했다.
- Python compileall, FastAPI 앱 로드, Ruff check 및 format --check를 통과했다. Ruff 범위는 backend/app 78개 파일이다. pytest 실행 중 라이브러리 관련 경고가 있었다.
- npm ci, ESLint, TypeScript 검사, Next.js Webpack 프로덕션 빌드와 시작을 확인했다. 프론트 3000, 백엔드 8000 포트를 사용했다. 루트 페이지와 프록시를 통한 health, 분석 접수, 진행, 결과 상세와 기록 HTTP 응답을 확인했다.
- SQLite DB 연결, 계산·모순·문서·평가 불가 데모 동작을 작업 과정에서 확인했다. PostgreSQL 방언으로 Alembic upgrade head --sql이 COMMIT까지 생성됐다. Docker 실행 파일이 없어 실제 Compose 시작과 PostgreSQL 적용은 확인하지 못했다.

## 16. 기존 테스트 실행 결과

분리된 SQLite 파일에서 기존 pytest 8개 중 6개 통과, 2개 실패다. test_result_not_ready는 데모에서 지원하지 않는 임의 문장도 접수된다고 가정한다. test_health는 pgvector 활성화를 요구한다. 기존 기대값과 테스트 코드를 수정하지 않았다. 신규 테스트·케이스·자동화는 작성하지 않았다.

## 17. AI Agent 작업 내역

Codex가 로컬 코드 경로 분석, 브랜치 생성, 애플리케이션과 설정 수정, 패키지 설치, 실행 확인, 문서화를 수행했다. 기존 팀의 대회 구현과 이번 변경을 구분했다. 외부 AI 서비스 호출, 키 요청, 커밋, 푸시, 원격 변경, 공개 작업은 하지 않았다.

## 18. 주요 설계 결정 및 근거

실행 재현성을 위해 Demo 기본 DB를 SQLite로 선택하고 PostgreSQL 전용 검색은 유지했다. 한 파이프라인에 단계별 샘플 분기를 두어 독립 계산과 저장 로직이 갈라지지 않게 했다. 기존 DB의 필수 숫자 열을 변경하지 않고 API 경계에서 평가 불가를 null로 전달한다. 이전 데이터의 산식 버전은 보존한다.

## 19. 미해결 문제 및 제약사항

실제 모델명, 계정 권한, 공급자 응답, 벡터 연산, 신규 Docker 이미지 빌드와 실DB 마이그레이션은 미확인이다. 자격 증명 패턴 일부를 Git 로그에서 확인했으나 포괄적인 유출 검사는 아니다. 진행 중 서버가 종료되면 활성 기록이 남아 같은 요청이 차단될 수 있다. 사용자 인증·작업 재개·다중 프로세스 중복 차단은 제공하지 않는다. 발췌문, 출처 분류와 모의 판단의 정확도에는 한계가 있다.

## 20. 추후 사용자 검증 필요 항목

공개 전 실제 참여자의 기여 범위와 기존 이미지 공개 권한을 확인할 필요가 있다. 지원 질문 범위와 점수 가중치는 이번 개선에서 정한 정책이다. 제품 목표에 맞는지와 실제 브라우저의 레이아웃, PostgreSQL 환경, 기존 테스트의 적용 범위는 별도 검토 대상이다.

---

# Phase 2

2026-12-15 · 최종 코드 및 문서 정비 · 기준 `c9eaac8`

## 1. 요약

서버가 분석 도중 종료되면 다음 기동에서 중단 상태를 정리하고, 사용자가 기록에서 다시 분석할 수 있도록 했다. 키가 없는 Demo도 문서와 질의를 임베딩해 키워드·벡터 결합 순위를 계산한다. 원래의 FastAPI BackgroundTasks, SQLAlchemy 모델, Next.js 화면과 Trust Score 2.0 산식을 유지했다.

## 2. 시작 상태

`git status -sb`에서 로컬 `refactor/evidence-demo`가 같은 이름의 원격 추적 브랜치에 연결되어 있었고 변경 목록은 비어 있었다. `git log -1 --oneline` 결과는 `c9eaac8 [fix]`였다. 3000·8000번 포트에서 기존 서버가 실행 중이어서 검증용 서버와 DB를 별도로 구성했다. 커밋, 원격 변경, 푸시 및 공개는 하지 않았다.

## 3. 발견한 문제

- 기존 접수 잠금은 중복 확인과 삽입만 보호했다. 작업 도중 프로세스가 종료되면 다음 서버가 이전 작업과 현재 작업을 구별하지 못해 같은 요청을 계속 거절할 수 있었다. 또한 결과와 완료 상태를 두 번에 나눠 커밋했다.
- Demo에서 문서 임베딩 단계를 건너뛰고 질의 벡터 목록을 비웠다. SQLite 검색에는 코사인 거리 연산이 없었다. 근거 탭은 결합 점수만 보여줬다.
- 실패한 기록에는 재분석 버튼이 없었고 홈의 최근 질문은 미완료 작업도 결과 화면으로 연결했다.
- 별도 프론트엔드 작업 폴더에서 `npm ci --offline`을 실행하자 잠금 파일의 @emnapi/runtime 항목 누락 관련 EUSAGE 오류가 발생했다. Windows 환경의 기존 Python 의존성 폴더에도 실행에 필요한 파일이 빠져 있었다.
- 앞선 문서 정리로 과거 산식과 API 설계서의 독립 파일은 이미 삭제되어 있었다. 남은 과거 자료와 현행 문서의 구분, 재시작 정책 및 검색 설명을 보완할 필요가 있었다.

## 4. 수정한 파일과 위치

아래는 저장소 루트 기준 경로다. 번호는 Phase 2 작업본의 기준 줄이며 함수명과 절 제목으로도 추적할 수 있다.

| 경로와 위치 | 변경 및 이유 |
|---|---|
| `backend/app/main.py` 29, lifespan | API가 요청을 받기 전에 실행권 획득과 중단 복구를 수행한다. |
| `backend/app/services/admission.py` 23·51·95, server_ownership / recover_interrupted / enqueue | DB별 단일 서버 실행권, 중단 상태 일괄 갱신, 중복 검사에서 활성 상태 기준을 공유한다. |
| `backend/app/services/pipeline.py` 65, _run | 대기 중인 작업만 시작한다. Demo의 질의와 임베딩 경로를 연결하고 최종 커밋을 통합한다. |
| `backend/app/services/pipeline_common.py` 12·33·78 | 미실행 단계의 라벨을 제거한다. 저장과 완료를 함께 커밋하고 기존 종료 상태에 실패를 덮어쓰지 않는다. |
| `backend/app/services/demo.py` 36·52, DemoEmbedding / DemoJudge | 안정적인 토큰 해시 벡터를 생성한다. 문서 예시에 비교 후보를 추가하고 질문별 조회 문장을 만든다. |
| `backend/app/services/embedding_service.py` 7 | 기존 모델의 벡터 차원 상수를 재사용한다. |
| `backend/app/services/verification.py` 303·336, embedding / evidence_selection | 모드에 맞게 문서와 질의에 같은 임베딩 구현을 선택하고 모의 벡터 여부를 저장한다. 빈 질의에는 공급자를 생성하지 않는다. |
| `backend/app/services/hybrid_search.py` 62·70·104 | SQLite 코사인 계산, DB별 벡터 후보 선택, 동점 순서 고정 및 공통 결합 계산을 담당한다. |
| `backend/app/utils/enums.py` 70 전후 | 참조되지 않는 열거형과 값 목록만 제거하고 실제 요청 검증 값과 단계 목록은 유지했다. |
| `backend/requirements.txt` pytest 항목 | 동기식 기존 테스트에서 쓰지 않는 pytest-asyncio를 직접 의존성에서 제외했다. |
| `frontend/app/analyze/page.tsx` 26~40 | 실패 시 사유와 분석 기록 이동 링크를 제공한다. |
| `frontend/components/history/HistoryCard.tsx` 86·102 | 실패 이력에서도 재분석하고 결과·진행·실패 사유 링크를 구분한다. |
| `frontend/components/home/RecentQuestions.tsx` 54 | 완료 여부에 따라 결과와 진행 화면을 구분한다. |
| `frontend/components/result/tabs/EvidenceTab.tsx` 25 | 검색 근거에 키워드·벡터·결합 점수를 표시한다. |
| `frontend/lib/constants.ts` 146, MOCK_BANNER_MESSAGE | 토큰 해시 임베딩이 모의 방식임을 안내한다. |
| `frontend/lib/types.ts` 523, HistoryItem | 결과가 없는 이력의 summary에 null을 허용한다. |
| `frontend/package-lock.json` 1479·2192 부근 | npm이 해석한 WASM 관련 전이 의존성 항목을 반영했다. 직접 의존성 목록은 그대로다. |
| `.gitignore` 하단 | 사용자 지정 SQLite 파일과 잠금·저널 파일을 제외한다. |
| `README.md` 실행·구성·배경 | 실행 예시와 모드 차이, 현재 문서 링크를 중심으로 간결하게 정리했다. |
| `docs/api.md` 상태와 응답 해석 | 중단 상태와 검색 필드, 평가 불가 응답을 명시했다. |
| `docs/architecture.md` 중단과 재시작·모드별 검색 차이 | 잠금 방식, 검색 계산, DB 차이와 한계를 기술했다. |
| `docs/trust-score.md` 첫 절 | 검색 관련도와 산식의 관계를 명시했다. 가중치는 그대로다. |

## 5. 삭제 및 이동한 파일

`frontend/public/file.svg`, `frontend/public/globe.svg`, `frontend/public/next.svg`, `frontend/public/vercel.svg`, `frontend/public/window.svg`는 소스와 문서에서 참조가 없는 기본 템플릿 자산이라 삭제했다. `assets/UI`의 이미지 10개는 파일 해시가 모두 다르고 대회 기록으로 보존했다.

| 기존 경로 | 현재 경로 | 이유 |
|---|---|---|
| docs/REFACTORING_REPORT.md | [docs/refactoring-report.md](refactoring-report.md) | 소문자와 하이픈으로 통일하고 기존 본문과 이번 기록을 분리했다. |
| docs/TEAM_TASKS.md | [docs/archive/team-tasks.md](archive/team-tasks.md) | 대회 당시 역할 기록을 보존하고 상대 링크를 수정했다. |
| docs/hackathon-notes.md | [docs/archive/hackathon-notes.md](archive/hackathon-notes.md) | 과거 학습 자료를 현행 명세와 분리하고 상대 링크만 갱신했다. |

## 6. 추가한 파일

- [docs/requirements.md](requirements.md)에서 TL-01~TL-25에 구현 조건과 예외 정책을 정리했다.
- [docs/development.md](development.md)에서 로컬·Compose·Real 설치와 종료, 설정, 마이그레이션 및 검사 방법을 다룬다.

## 7. 문서와 추적 기준

루트 README는 시작 안내다. 조회 계약은 API 문서, 데이터 관계와 검색 흐름은 구조 문서, 점수 기준은 산식 문서에서 관리한다. 소규모 DB 설명은 구조 문서에 통합했다. 옛 절차가 필요한 경우에만 archive를 참고한다. Phase 1 수치와 제약은 당시 관찰을 보존했다. 현재 버전의 수치와 상태는 아래 내용을 기준으로 한다.

## 8. 문서 검토 결과

파일명은 docs 아래에서 소문자와 하이픈으로 통일했다. 저장소 문서의 상대 링크를 확인했고 소문자로 변환했을 때 충돌하는 배포 대상 경로가 없었다. Git에 포함할 파일에서 대표적인 공급자 키 접두사와 개인키 헤더를 검사했으며 일치 항목이 없었다. 포괄적인 비밀정보 감사는 수행하지 않았다.

## 9. 기능 요구사항

입력과 모드, 분석·검색·판정, 조회·재분석·중단 복구를 25개 요구사항으로 구분했다. 입력 조건, 정상 처리, 산출물, 예외 처리와 API 또는 담당 모듈을 포함한다. 신규 테스트, 테스트 명세, 테스트 계획 및 자동화는 작성하지 않았다.

## 10. 분석 상태 관리 결과

별도 SQLite 파일을 사용하는 Uvicorn 프로세스를 분석 도중 종료했다. DB에는 processing, claim_consolidation, 32%가 남아 있었다. 재기동 로그에서 복구 한 건을 확인했다. DB 상태는 failed, 오류 코드는 ANALYSIS_INTERRUPTED였고 마지막 단계와 진행률은 유지됐다. 재분석은 새 ID로 완료됐다. 이전 완료 이력도 유지됐다.

같은 SQLite 파일로 두 번째 서버를 시작하자 실행권 충돌로 기동이 거부됐다. 실행 중 동일 요청의 ALREADY_RUNNING 응답도 확인했다. 정상 작업을 경과 시간만으로 종료하지 않는다. 처리 중단 시 이미 수행한 외부 호출을 자동 반복하지 않는다.

## 11. Hybrid Search 결과

로컬 문서 요청에서 문서 2개와 1536차원 모의 벡터 2건이 저장됐다. 실제 상세 응답에서 채택된 근거의 키워드 점수 1.0, 코사인 유사도 0.17678, 결합 점수 0.67071을 관찰했다. 표시값은 반올림된 수치다. 같은 질문의 후속 조회에서도 같은 값이 나타났다. 해당 분석의 Trust Score는 98.5, 산식 버전은 2.0이었다. 두 종류의 점수는 역할이 다르다. 이 수치는 실제 모델 품질이나 의미 검색 정확도 측정값이 아니다.

## 12. 미사용 코드와 의존성

Python 소스의 열거형과 상수 참조, 함수명 사용, 프론트엔드 컴포넌트 import와 정적 자산 경로를 검토했다. 사용하지 않는 열거형 11개와 대응하는 값 목록 11개, 상세 단계 라벨 5개를 정리했다. 화면의 7개 표시 단계와 실제 분석 단계는 유지했다. 기존 DB의 필수 열과 과거 결과 해석에 필요한 필드, API 요청·응답 스키마는 유지했다. 별도 인프라나 ML 라이브러리를 추가하지 않았다.

## 13. 실행 환경

Windows에서 Python 3.12.13과 Node.js 24.12.0을 사용했다. py 런처에 등록된 Python이 없어 LibreOffice 번들 Python과 프로젝트 내부 전용 패키지 디렉터리를 사용했다. 기존 .deps의 일부 모듈이 불완전해 `python -m pip install --target .packages --no-compile -r backend/requirements.txt ruff==0.17.7` 방식으로 설치했다. 하위 경로 접근 문제로 실행본은 .deps/phase2에 복사했다. 설치 중 사용한 중복 .packages는 정리했다.

이 설치 시점에는 pytest-asyncio가 포함되어 있었다. 직접 의존성에서 제거한 뒤 플러그인 자동 로드를 끄고 같은 테스트를 다시 실행했다. 최종 requirements 파일로 새 표준 가상환경을 만드는 절차는 별도로 재실행하지 못했다.

기존 서버와 충돌하지 않도록 웹은 3012, API는 8012, SQLite는 backend/phase2.sqlite3을 사용했다. 웹은 .deps/ui에 별도 빌드했고 앱·컴포넌트·설정·잠금 파일 등 빌드 소스가 현재 작업 파일과 일치하는지 비교했다. README는 기본 포트 3000과 8000을 안내한다.

## 14. 실행한 검사

아래 명령은 실제 실행한 명령의 핵심 인자다. 임시 경로, 출력 필터, 로컬 전용 환경변수는 생략했다.

| 명령 또는 확인 경로 | 관찰 결과 |
|---|---|
| `python -m compileall -q app alembic ../main.py` | 구문 오류 없음 |
| `ruff check app`, `ruff format --check app` | 검사 통과, 78개 파일 형식 일치 |
| `python -m uvicorn app.main:app --host 127.0.0.1 --port 8012` | 모듈 import, 앱 시작, SQLite 연결 및 재시작 확인 |
| `python -m alembic upgrade head --sql` | PostgreSQL 방언으로 기존 리비전 SQL 생성, COMMIT까지 확인 |
| `npm.cmd install --package-lock-only --ignore-scripts` 후 `npm.cmd ci` | 잠금 파일 보완 후 별도 폴더 설치 성공 |
| `.\node_modules\.bin\tsc.cmd --noEmit`, `npm.cmd run lint` | 타입 검사와 ESLint 통과 |
| `npm.cmd run build`, `npm.cmd start -- -H 127.0.0.1 -p 3012` | Webpack 프로덕션 빌드와 실행 성공 |
| `curl.exe http://127.0.0.1:3012/`, `curl.exe http://127.0.0.1:3012/api/v1/health` | 홈 HTTP 200, 프록시를 통한 DB 연결 확인. SQLite의 pgvector는 비활성 |
| `Invoke-RestMethod`로 분석·진행·요약·상세·이력·재분석 호출 | 네 가지 데모 흐름에서 독립 계산, 모순, 문서 검색, 평가 불가를 관찰했다. 새 ID와 이전 이력을 조회했다. |
| `PRAGMA integrity_check`, `PRAGMA foreign_key_check` | 검증용 SQLite 파일에서 ok, 외래 키 위반 행 없음 |
| `git diff --check`, `git check-ignore` | 공백 오류 없음. 로컬 환경 파일, SQLite와 잠금 파일, 가상환경, 빌드·패키지 경로가 무시됨 |

## 15. 기존 테스트 실행 결과

`python -m pytest -q --tb=short`를 별도 SQLite DB에서 실행했다. 플러그인 자동 로드를 비활성화한 최종 실행에서도 **8개 중 6개 통과, 2개 실패**였다.

- `test_result_not_ready`는 지원 범위 밖의 질문을 접수한 뒤 ID를 읽으려다 실패했다. 현재 Demo는 접수 시 해당 요청을 거절한다.
- `test_health`는 pgvector 활성화를 전제로 한다. SQLite에서는 비활성으로 보고한다.

Starlette와 AnyIO 연동의 사용 중단 경고, Pydantic의 타입 경고가 남았다. 테스트 기대값에 맞추기 위해 앱 동작을 바꾸지 않았다.

## 16. 테스트 코드 보존

작업 전후 `git status --short -- backend/tests`가 비어 있었고 `git diff --exit-code HEAD -- backend/tests`의 종료 코드는 0이었다. 기존 5개 파일의 Git 인덱스 해시는 동일했다. 기준 테스트 트리는 `2e2ae79f14f3857b9251370f8a56073fd58de23a`다.

## 17. 기능 유지

기존 네 화면과 결과 탭, 분석·기록·재분석 API, 모델 공급자, 결정적 검증, 검색과 저장 경로를 유지했다. 기존 DB 스키마와 `backend/app/services/trust_score_calculator.py`는 변경하지 않았다. 브라우저에서 실제로 탭을 조작하거나 모든 외부 경로를 실행한 것은 아니다.

## 18. 정량 비교

이전 기준은 Phase 1 보고서의 수치 대신 이번 작업 시작 커밋 c9eaac8에서 다시 집계했다. 프로젝트 범위는 backend/app과 frontend의 .py, .ts, .tsx 소스이며 생성 파일을 제외하고 공백과 주석을 포함했다.

| 항목 | 시작 | Phase 2 |
|---|---:|---:|
| 애플리케이션 소스 파일 | 114 | 114 |
| 소스 줄 수 | 10,314 | 10,324 |
| 최대 모듈 줄 수 | 574 | 574 |
| backend/requirements.txt 직접 항목 | 17 | 16 |
| 프론트엔드 직접 런타임·개발 항목 합 | 13 | 13 |
| 실제 파이프라인 상세 단계 | 17 | 17 |
| 단계 라벨 | 22 | 17 |
| 기본 SVG 템플릿 | 5 | 0 |
| 기존 테스트 통과·실패 | 6·2 | 6·2 |

시작 시 테스트 수치는 이전 보고값이다. 소스 크기와 모의 데이터 결과로 생산성·정확도·성능 향상률을 추정하지 않았다.

## 19. 남은 제약과 미검증 범위

Docker 실행 파일이 없어 Compose와 PostgreSQL·pgvector, PostgreSQL 자문 잠금, 실제 마이그레이션 적용은 확인하지 못했다. 실제 API 키나 외부 AI·검색·임베딩 서비스는 사용하지 않았다. SQLite의 로컬 파일 잠금은 공유 네트워크 드라이브를 전제로 하지 않는다. 서버가 살아 있는 상태에서 영구 정지한 작업은 시간 기준으로 강제 종료하지 않는다. 재시작 복구는 단일 서버 및 실행권 유지가 전제다. 잠금 도입 이전 서버와 동시에 같은 DB를 사용해서는 안 된다.

## 20. 소유자 확인 사항

공개 전 팀원별 실제 기여 범위와 대회 이미지 공개 권한을 확인할 필요가 있다. 과거 테스트의 적용 환경과 신규 QA 학습 범위는 소유자에게 남겼다. 실제 공급자 사용 여부, 계정별 모델 접근 권한과 비용은 이번 정비에서 판단하지 않았다.
