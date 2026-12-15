# 현행 구조와 검증 흐름

[실행](../README.md) · [요구사항](requirements.md) · [API](api.md) · [산식](trust-score.md) · [작업 기록](refactoring-report.md#phase-2)

해커톤 당시의 [팀 역할](archive/team-tasks.md)과 [테스트 학습 자료](archive/hackathon-notes.md)는 별도로 보존했다.

## 구성

```mermaid
flowchart TD
  UI[Next.js 페이지와 결과 탭] --> Client[lib/api.ts]
  Client --> API[FastAPI routers / schemas]
  API --> Queue[admission.py]
  Queue --> Run[pipeline.py]
  Run --> Claims[답변과 주장 통합]
  Claims --> Verify[verification.py]
  Verify --> Calc[결정적 검사]
  Verify --> Retrieve[문서 저장과 검색]
  Retrieve --> Judge[근거 선정과 주장 판정]
  Calc --> Review[review.py]
  Judge --> Review
  Review --> Store[result_storage.py]
  Store --> Score[trust_score_calculator.py]
  Store --> DB[(SQLAlchemy)]
  API --> Read[progress_builder / result_builder / history_service]
  Read --> DB
```

### 질문과 작업 상태

1. `routers/refine_prompt.py`에서 질문 유형, 검증 기준, 키워드, 구체화 문장을 생성한다. Demo는 규칙을 사용한다. Real의 구체화 요청에서 모델 응답을 신뢰할 수 없으면 503을 반환한다.
2. 원문 또는 확정 문장을 `routers/analyze.py`로 전송한다. `admission.py`가 모드와 지원 질문을 확인하고 같은 모드·목적·질문의 활성 요청을 차단한다. 프로세스 내부에서 중복 검사와 저장을 한 번에 한 요청씩 수행한다.
3. 질문 저장 후 FastAPI BackgroundTasks가 별도 세션으로 실행한다. `utils/enums.py`는 상세 단계와 7개 표시 단계의 대응을 정의한다. 시작 단계와 완료 시점의 진행률을 DB에 기록한다. 비율은 단계별 이정표이며 실제 경과 시간 비중과 다르다. 선택적 단계는 작업 없이 지나갈 수 있다.
4. 예외가 발생하면 현재 트랜잭션을 롤백하고 이전에 커밋한 단계와 실패 상태를 남긴다. DB 자체가 중단되면 상태 갱신도 실패할 수 있다. 사용자 입력·공급자 원문 대신 오류 종류와 작업 ID를 중심으로 기록한다.

### 중단과 재시작

`main.py`의 lifespan이 요청을 받기 전에 `admission.server_ownership`으로 DB별 단일 서버 실행권을 얻는다. SQLite는 같은 디렉터리의 `<DB 파일>.lock`에 별도 SQLite 연결로 배타 트랜잭션을 유지한다. 애플리케이션 DB에는 장기 쓰기 잠금을 걸지 않는다. PostgreSQL은 연결 풀에 반환하지 않는 전용 연결에 세션 자문 잠금을 건다. 실행권을 얻지 못한 서버는 시작을 중단한다.

실행권을 얻으면 `recover_interrupted`가 이전 서버의 queued·processing을 한 트랜잭션에서 failed로 바꾼다. 마지막 단계와 진행률을 보존하고 종료 시각, 안내 문구와 `ANALYSIS_INTERRUPTED`를 기록한다. 자동 재호출은 없으며 재분석은 새 ID로 시작한다. 결과와 완료 상태는 같은 트랜잭션으로 저장한다.

분석 시간이 길다는 이유만으로 만료 처리하지 않는다. 프로세스가 살아 있는 동안 장시간 정지한 작업은 자동으로 감지하지 않는다. 단일 서버·로컬 파일시스템 또는 안정적인 PostgreSQL 세션을 전제로 한다. 이전 버전과 동시 실행, 잠금 연결 단절 후 다른 서버의 동시 기동, 다중 워커 운영은 지원하지 않는다.

### 답변과 주장

- `agents/answer_agent.py`와 `services/llm`이 독립 답변을 병렬 요청한다. Claude와 Gemini는 직접 키가 없을 때 OpenRouter 설정을 사용할 수 있다. Judge를 지정하면 해당 공급자를 사용한다. JSON 출력은 `agents/schemas.py`로 검사하며 형식 복구는 한 번만 한다.
- `pipeline.py`에서 성공한 답변의 주장만 추출한다. 통합 결과를 공백·대소문자로 정규화해 같은 주장에 출처 모델을 합친다. Judge 통합 실패 시 원본 추출 목록으로 진행한다. 통합 상한은 12개다. 표현이 다른 동의문이나 부정문 구분은 여전히 모델에 의존한다.
- `services/demo.py`는 정해진 답변과 문서, 의미 평가를 공급한다. 문서·주장·근거·위험·점수·최종 답변은 매 실행 시 구성한다. 독립 계산은 실제로 수행한다. 데모 모델 간 차이는 서비스 품질 비교 근거로 사용할 수 없다.

### 검증과 검색

- `deterministic_verification.py`는 허용된 AST 노드와 연산만 해석한다. 수식 길이와 거듭제곱 범위를 제한한다. 계산·논리·단위·진법 변환 입력이 잘못된 경우 검증 실패로 남기며 반박 근거를 만들지 않는다.
- Real은 Tavily에 중복 제거한 검색어를 병렬 요청한다. 같은 분석에서 URL·본문 해시 중복을 제외한다. `chunking.py`가 문장을 분할하고 문서 안에서 중복 청크를 거른다. 문서 본문과 검색 질의의 임베딩 입력은 각각 중복을 제거한다. 다른 분석 간에는 공유하지 않는다.
- `hybrid_search.py`는 키워드 후보와 벡터 후보의 합집합을 사용한다. 한 쪽에만 존재하면 다른 점수는 0이다. 각 청크의 결합 점수는 `round(0.6 × keyword + 0.4 × vector, 5)`다. 반올림 전 원점수로 결합한다. 내림차순으로 정렬하고 동점은 URL과 청크 순번으로 결정한다. 문서당 첫 청크만 남기며 기본 5개 후보를 전달한다.
- `verification.py`는 검색 결과를 외부 데이터로 전달하고 모델 지시문과 구분한다. 허용 후보 ID로 근거를 선정하고 판정 단계에 발췌문과 근거 ID를 전달한다. 지지·모순은 각각 인용된 근거의 관계와 맞아야 한다. 문서 내 지시 무시 요청과 ID 검사만으로 모든 프롬프트 주입을 차단할 수는 없다.
- `review.py`가 일치점, 모순과 위험을 정리한다. 교차 검토 실패 시 합의를 합성하지 않는다. 판정된 주장이 없거나 답변 생성이 실패하면 검증된 핵심 주장 중심으로 조립하고 부족한 근거를 명시한다. 최종 인용은 저장된 ID로 제한한다.

### 모드별 검색 차이

| 항목 | SQLite Demo | PostgreSQL Demo | PostgreSQL Real |
|---|---|---|---|
| 자료 | 내장 문서 | 내장 문서 | Tavily |
| 키워드 | 공백 분리·중복 제거한 검색어 중 본문에 포함된 비율 | simple 전문 검색과 ts_rank_cd | 같은 전문 검색 |
| 임베딩 | 토큰 해시 | 토큰 해시 | OpenAI |
| 벡터 | Python으로 코사인 유사도 계산 | pgvector 코사인 거리 | pgvector 코사인 거리 |

`DemoEmbedding.embed`는 대소문자를 정규화한 단어마다 SHA-256 앞 4바이트를 1536으로 나눈 나머지 위치에 출현 횟수를 더한다. 질문과 주제어를 결합한 질의 및 각 문서 청크를 같은 방법으로 변환한다. 청크 벡터에는 `is_mock=true`와 `demo-token-hash-v1`을 기록한다. 검색어와 문서가 겹치면 유사도가 높아질 수 있다. 해시 충돌과 어휘 차이가 있으므로 실제 의미 검색 성능을 나타내지 않는다.

SQLite는 두 벡터의 내적을 길이의 곱으로 나누며 길이가 0이면 0을 사용한다. PostgreSQL은 질의당 코사인 거리 상위 50개에서 거리 값을 1에서 뺀다. 두 경로 모두 0~1로 제한하고 여러 질의 중 청크별 최댓값을 사용한다. 같은 분석에 속한 청크만 검색한다. 계산 전용 질문과 검색 문서가 없는 요청에서는 문서 벡터가 생성되지 않는다. 임베딩 실패 시 가능한 키워드 결과를 유지한다.

## 데이터와 운영 경계

`questions`의 UUID가 분석 단위다. `ai_responses`는 질문과 모델별로, `claims`는 질문과 표시 ID별로 고유하다. `claims.source_models`는 출처 이름 목록이다. 문서는 `search_documents → document_chunks → document_embeddings`로 연결된다. `evidences`는 주장과 문서 청크 또는 `deterministic_checks`를 연결한다. `risks`는 질문 또는 주장에 연결되고 `trust_scores`와 `final_results`는 각각 질문당 한 건이다. 재분석은 `reanalysis_of_question_id`에 원본을 기록한다.

PostgreSQL은 기존 Alembic 리비전 `0d024f7c87ea`와 vector·pgcrypto 확장이 필요하다. SQLite에서는 `db/local.py`가 UUID, JSON, 시간 기본값 및 검색 열을 호환 처리하고 외래 키 검사를 활성화한다. SQLite 스키마 자동 생성은 기존 테이블을 업그레이드하지 않는다. Postgres 마이그레이션은 SQLite에 적용하지 않는다.

실행과 종료, DB 설정 및 검사 도구는 [개발 환경](development.md)에 정리했다.
