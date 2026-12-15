# TrustLens 개선 보고서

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

frontend/data/mockData.ts, frontend/lib/mockEngine.ts, services/mock_data_generator.py, mock_pipeline.py의 중복 결과 경로를 없앴다. 기존 real_pipeline.py의 계산·검색·에이전트 연결을 공통 모듈로 분리했다. 프론트엔드의 uuid 및 @types/uuid 직접 의존성을 제거했다. 이후 문서 정리에서 중복된 해커톤 설계서와 도구별 안내를 제거했다. [팀 기록](TEAM_TASKS.md), [기존 테스트 학습 자료](hackathon-notes.md)와 테스트 코드는 보존했다.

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
