# API 계약

[기능 요구사항](requirements.md) · [분석 흐름](architecture.md) · [점수 해석](trust-score.md)

기본 주소는 `http://127.0.0.1:8000`이다. 웹은 같은 출처의 `/api`를 사용한다. 전체 JSON 필드와 스키마는 실행 중인 [Swagger UI](http://127.0.0.1:8000/docs)에서 확인한다.

| 메서드와 경로 | 입력과 동작 | 성공 응답 |
|---|---|---|
| GET /api/v1/health | DB 연결 및 확장 확인 | 200, status, use_mock, database_connected, pgvector_enabled |
| POST /api/refine-prompt | question, answer_purpose | 200, 원문·개선안·유형·검증 기준·검색어 |
| POST /api/analyze | question, original_question, answer_purpose, 선택 refined_question | 202, question_id와 초기 상태 |
| GET /api/progress/{id} | 분석 UUID | 200, 단계·진행률·모델 상태·산출물 수·오류 |
| GET /api/result/{id} | 완료된 분석 UUID | 200, 실행 모드·요약·답변·주의·모델별 점수·산식 |
| GET /api/result/{id}/detail | 완료된 분석 UUID | 200, 모델 응답·주장·계산·근거·교차 검토·위험·연결 정보 |
| GET /api/history | 선택 필터와 페이지 범위 | 200, items, total, limit, offset |
| POST /api/reanalyze/{id} | JSON 객체, 선택 answer_purpose | 202, 기존 ID와 새로운 분석 ID |

## 상태와 응답 해석

같은 모드·확정 질문·목적의 queued 또는 processing 요청은 `409 ALREADY_RUNNING`으로 거부한다. 서버 재시작 시 중단된 분석은 failed가 되며 progress의 error_message에서 이유를 받는다. 저장된 내부 오류 코드는 `ANALYSIS_INTERRUPTED`이며 별도 API 응답 필드는 아니다. 실패 결과를 직접 조회하면 `409 ANALYSIS_FAILED`, 완료 전 조회는 `409 RESULT_NOT_READY`이다.

상세 응답의 evidences에서 keyword_score, vector_score, hybrid_score는 검색 관련도다. 0~1 범위이며 검색하지 않은 계산 근거에서는 null일 수 있다. relation은 지지·반박·중립을 구별한다. 데모에서도 실행 모드 값은 호환을 위해 mock을 사용한다. 이전 기록은 새 벡터 점수로 소급 계산하지 않는다. summary의 trust_score와 breakdown의 total_score는 평가 불가일 때 null이다.

## 입력과 필터

- 입력창은 2~2000자의 질문과 하나의 목적을 받는다. 목적은 fact_check, concept_understanding, decision_support, evidence_focused, risk_analysis 중 하나다. 질문 개선은 원문을 보존한다. 실제 분석은 확정된 question을 사용한다. Demo에서는 홈 예시 또는 해당 규칙으로 생성된 개선안만 분석한다.
- 접수 후 queued → processing → completed 또는 failed로 진행한다. 웹은 2초 간격으로 상태를 조회하고 종료 또는 통신 오류에서 중단한다. 남은 시간은 제공하지 않는다. 일부 공급자가 실패해도 다른 응답에서 주장을 얻으면 진행할 수 있다.
- 결과는 상태가 completed일 때만 제공한다. execution_mode는 mock 또는 real이다. 판정 결과는 verification_status, 수행 경로는 verification_mode, 판단 설명은 verification_reason에 담는다. 실패 여부는 상태와 경로를 함께 해석한다. 인용한 근거의 관계는 support, contradict, neutral로 구분한다.
- history는 search, status, provider, min_score, max_score 필터를 지원한다. 점수는 0~100이며 최소가 최대를 넘으면 거부한다. 점수 필터는 평가 불가를 제외한다. sort는 newest, oldest, score_high, score_low다. limit은 1~100, 기본 20이며 offset은 0 이상이다. 재분석은 현재 서버 모드에서 별도 기록으로 생성한다.
- 실패 응답의 error에는 code, message, details가 있다. 없는 분석은 404, 완료 전 조회·분석 실패 조회·동일 분석 진행 중 재요청은 409, 잘못된 입력과 미지원 Demo 질문은 422, Real 필수 설정 누락과 SQLAlchemy 작업 오류는 503이다. 예상치 못한 요청 오류는 500으로 일반화한다. 이미 접수된 작업의 실패는 진행 상태를 통해 전달한다.
- SQLite의 pgvector_enabled=false는 정상이다. health의 DB 연결 성공만으로 공급자 접근이나 실제 벡터 연산 성공을 판단할 수 없다.
