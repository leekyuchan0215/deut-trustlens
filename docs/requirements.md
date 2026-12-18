# 기능 요구사항

Phase 2의 구현 범위를 정의한다. 각 행은 기능, 입력 조건, 처리 규칙, 사용자나 다음 단계가 받는 출력, 예외 정책을 나타낸다. HTTP 경로와 필드 정의는 [API 계약](api.md), 점수의 가중치와 등급은 [Trust Score](trust-score.md), 처리 순서는 [구조 문서](architecture.md)를 따른다.

경로에 별도 표시가 없는 Python 모듈은 `backend/app/services/` 기준이다. `routers/`, `schemas/`, `agents/`, `core/`는 `backend/app/` 아래에 있다. 분석 내부 단계는 `POST /api/analyze` 또는 `POST /api/reanalyze/{id}`에서 시작하고 `GET /api/result/{id}/detail`에서 산출물을 조회한다.

## 입력과 실행

| ID · 기능 | 입력 조건 | 정상 처리 | 출력 | 예외 정책 | 관련 API · 모듈 |
|---|---|---|---|---|---|
| TL-01 질문 입력 | 웹에서 공백을 제거한 2~2000자와 목적 하나 | 길이를 확인하고 원문을 유지한다 | 개선 요청에 질문과 목적을 전달한다 | 범위 밖이면 화면에서 요청을 중단한다. API는 잘못된 필드와 공백 입력을 거부한다 | POST /api/refine-prompt · frontend/app/page.tsx, schemas/refine_prompt.py |
| TL-02 질문 분석과 구체화 | 유효한 질문과 목적 | Demo는 규칙을 사용하고 Real은 모델에 유형·검증 방식·키워드·개선안을 요청한다 | 사용자가 원문 또는 개선안을 확정한다 | Real 개선 서비스 실패는 503이다. 접수 후 분류 단계에서 모델 실패 시 규칙 분류를 사용하고 주의사항에 남긴다 | POST /api/refine-prompt · routers/refine_prompt.py, agents/question_agent.py, question_analysis.py |
| TL-03 분석 접수 | 확정 질문, 원문, 목적과 선택 개선안 | 모드와 중복 여부를 확인한 뒤 질문을 저장하고 작업을 예약한다 | 202, 새 UUID, queued 상태와 초기 진행률 | 동일 모드·질문·목적의 대기 또는 처리 중 작업은 409다. 실패·완료 이력은 재요청을 막지 않는다 | POST /api/analyze · routers/analyze.py, admission.py |
| TL-04 Demo 모드 | USE_MOCK=true, 지원 질문 또는 해당 규칙의 개선안 | 모델 답변·검색 자료·의미 판정은 샘플을 사용하고 로컬 임베딩, 계산, 순위, 저장은 직접 수행한다 | 실행 모드 mock, 화면에 모의 데이터 안내 | 지원하지 않는 문장은 분석 접수 시 422다. 질문 구체화 가능 여부와 분석 가능 여부는 다르다 | GET /api/v1/health, POST /api/analyze · demo.py, frontend/components/layout/AppShell.tsx |
| TL-05 Real 모드 | USE_MOCK=false, PostgreSQL 주소, OpenAI·Tavily 및 선택 Judge 설정 | 실제 공급자 클라이언트를 구성하고 외부 응답을 공통 파이프라인에 전달한다 | 실행 모드 real과 공급자별 상태 | 설정 검사 실패는 503이다. 실패 시 Demo로 자동 전환하지 않는다 | POST /api/refine-prompt, POST /api/analyze · core/config.py, admission.py, llm/router.py |

## 주장과 검증

| ID · 기능 | 입력 조건 | 정상 처리 | 출력 | 예외 정책 | 관련 모듈 |
|---|---|---|---|---|---|
| TL-06 다중 답변 | 접수된 질문과 분석 정보 | Real에서 GPT·Claude·Gemini에 병렬로 독립 요청하고 Demo에서 모델별 샘플을 구성한다 | 모델명, 응답 상태, 본문과 가능한 호출 메타데이터 | 일부 실패 시 성공 응답을 사용한다. 모두 실패하면 분석을 종료한다 | agents/answer_agent.py, pipeline.py |
| TL-07 주장 추출·통합 | 성공한 비어 있지 않은 답변 | 검증할 주장을 추출하고 정규화한 문장별로 출처 모델을 합친다. 통합 후 최대 12개를 사용한다 | 주장 ID, 중요도, 유형, 출처 모델과 검증 기준 | 통합 실패 시 추출 목록을 사용한다. 남은 주장이 없으면 실패다 | agents/claim_agent.py, pipeline.py |
| TL-08 결정적 검증 | 계산·규칙·변환 대상으로 분류되고 구조화된 주장 | 허용된 연산으로 독립 계산한 값을 주장과 비교한다 | 계산 기록, 판정 사유, 일치·불일치에 따른 지지·반박 근거 | 입력을 해석할 수 없으면 검증 한계를 남기고 반박 근거를 만들지 않는다 | verification.py, deterministic_verification.py |
| TL-09 외부 근거 검색 | 웹 검증이 필요한 주장과 생성한 질의 | 중복 질의를 제거하고 Real은 Tavily, Demo는 로컬 문서를 사용한다 | URL·본문 해시로 중복을 거른 분석별 문서 | 질의 생성 실패 시 정규화 문장을 활용한다. 전부 실패하면 검색 실패를 기록하며 결과 없음과 구분한다 | verification.py, tavily_service.py, demo.py |
| TL-10 문서 분할·임베딩 | 본문이 있는 문서와 검색 질의 | 문서를 분할하고 중복 청크를 제거한다. Demo는 토큰 해시, Real은 외부 임베딩을 사용한다 | 청크, 해시, 1536차원 문서 벡터와 공급자·모의 여부. 질의 벡터는 검색에 사용한다 | 문서가 없으면 저장을 건너뛴다. 공급자 임베딩 실패 시 키워드 검색을 유지한다 | chunking.py, verification.py, embedding_service.py, demo.py |
| TL-11 키워드 검색 | 동일 분석의 청크와 키워드 | SQLite는 검색어 포함 비율, PostgreSQL은 전문 검색 순위를 계산한다 | 청크별 키워드 점수 | 일치하지 않는 청크는 키워드 후보에서 빠진다. 벡터 후보에는 남을 수 있다 | hybrid_search.py · _keyword_scores |
| TL-12 벡터 검색 | 동일 분석의 벡터와 질의 벡터 | SQLite는 내적과 길이로 유사도를 계산한다. PostgreSQL은 질의당 거리 상위 50개를 사용한다 | 청크별 0~1의 최대 코사인 유사도 | 질의 벡터가 없으면 벡터 후보는 비운다. SQLite에서 차원이 다르면 영벡터도 `ValueError`를 발생시킨다. 차원이 같고 하나라도 영벡터면 유사도는 0이다 | hybrid_search.py · _vector_scores |
| TL-13 결합 검색 | 키워드·벡터 후보 합집합 | 키워드 60%와 벡터 40%를 합산하고 점수순, 동점 시 URL·청크 순번순으로 정렬한다 | 문서별 최상위 청크 한 개, 기본 최대 다섯 후보 | 한쪽 점수가 없으면 해당 항을 0으로 둔다. 후보가 없으면 빈 목록이다. `top_k`가 0 또는 음수면 검색을 수행하지 않고 빈 목록을 반환한다 | hybrid_search.py · search |
| TL-14 근거 선정 | 검색 후보와 주장 | Judge가 발췌문을 검토한다. 선택한 후보 ID를 실제 문서·청크에 연결한다 | 출처, 검색 점수, 지지·반박·중립 관계와 선정 사유 | 미등록·중복 ID는 무시한다. Judge 실패 시 검색 순위만으로 근거를 채택하지 않는다 | verification.py · evidence_selection |
| TL-15 주장 판정 | 독립 검증이 끝나지 않은 주장과 선정 근거 | Judge 판정과 인용한 근거의 관계를 대조한다 | 상태, 수행 경로, 판단 사유와 한계 | 근거 없음과 Judge 오류는 수행 경로로 구분한다. 관계가 맞지 않으면 지지·반박을 확정하지 않는다 | verification.py · claim_verification |
| TL-16 교차 검토 | Real의 성공 답변 두 개 이상 또는 Demo의 통합 주장 | 일치점·모순·누락을 검토한다. Demo는 출처와 독립 판정을 활용한다 | 교차 검토 결과와 처리 모드 | 응답 부족 또는 검토 실패 시 일치를 가정하지 않는다 | review.py · cross_review, pipeline.py |
| TL-17 위험 분석 | 주장·판정·근거·교차 검토 | 위험 유형과 대표 주장별로 중복을 제거하고 심각도와 해소 여부를 반영한다 | 위험 목록, 영향받은 주장, 감점 | Demo 또는 위험 모델 실패 시 관찰 가능한 모순과 낮은 출처 품질을 규칙으로 처리한다 | review.py · risk_analysis |
| TL-18 Trust Score | 중요도, 판정, 인용 지지 출처, 독립 검증, 위험 | 2.0 산식을 적용하고 모델별로 해당 모델이 언급한 주장만 모은다 | 종합점, 등급, 산식 버전, 사유와 모델별 점수 | 지지·모순 판정이 전혀 없으면 평가 불가다. 해당 모델에 주장이 없으면 모델 점수가 null이다 | trust_score_calculator.py, result_storage.py |
| TL-19 최종 답변 | 검증된 주장과 근거·위험 | Real은 답변을 생성하고 설정에 따라 재검토한다. 인용 URL과 제목은 저장된 근거에서 가져온다 | 요약·답변·주의사항·인용 | Demo, 지지 판정 부재 또는 생성 실패 시 검증된 핵심 주장으로 조립한다. 부족하면 한계를 명시한다 | review.py, result_storage.py |

## 조회와 복구

| ID · 기능 | 입력 조건 | 정상 처리 | 출력 | 예외 정책 | 관련 API · 모듈 |
|---|---|---|---|---|---|
| TL-20 진행 상태 | 접수된 분석 ID | 상세 단계를 표시 단계 일곱 개로 묶고 웹에서 2초 간격으로 조회한다 | 단계, 진행률, 모델 상태, 수량 | 완료·실패 또는 통신 오류에서 조회를 중지한다. 실패 사유를 표시한다 | GET /api/progress/{id} · progress_builder.py, frontend/hooks/useAnalysisPolling.ts |
| TL-21 결과 조회 | 완료된 분석 ID | 요약과 상세 데이터를 읽어 결과 탭에 표시한다 | 모델·주장·근거·위험·그래프와 점수 설명 | 없는 ID는 404, 미완료 또는 실패한 작업은 409다 | GET /api/result/{id}, /detail · routers/result.py, result_builder.py |
| TL-22 분석 기록 | 검색어, 상태, 점수 범위, 모델, 정렬, 페이지 조건 | 필터를 적용하고 응답 모델과 결과를 일괄 조회한다 | 기록 목록, 전체 수, 페이지 범위와 실행 모드 | 점수 범위가 역전되면 422다. 점수 필터는 평가 불가를 제외한다 | GET /api/history · history_service.py |
| TL-23 재분석 | 원본 ID와 선택 목적 | 원래 질문을 현재 모드로 접수하고 원본을 참조하는 별도 이력을 만든다 | 새 UUID와 기존 UUID. 화면에서 완료·실패 기록 모두 재분석 가능 | 없는 원본은 404다. 중복·모드 제한은 신규 접수와 같다 | POST /api/reanalyze/{id} · routers/reanalyze.py, admission.py |
| TL-24 중단 복구 | 서버 기동 시 DB 실행권 확보 | 남아 있는 queued·processing만 실패로 변경한다. 기존 단계와 진행률을 유지한다 | 중단 안내와 종료 시각을 기록하고 재요청을 허용한다 | 실행권을 얻지 못하면 서버 시작을 중단한다. 시간 경과만으로 활성 작업을 취소하지 않는다 | GET /api/progress/{id} · main.py, admission.py |
| TL-25 오류 처리 | 잘못된 입력, DB·공급자·백그라운드 오류 | 동기 요청 오류와 접수 이후 작업 실패를 구분한다 | error.code, message, details 또는 상태 조회의 error_message | 예상하지 못한 오류의 원문은 응답에 포함하지 않는다. DB 장애 시 실패 상태 저장도 지연될 수 있다 | 전체 API · core/errors.py, pipeline.py, pipeline_common.py |

## TL-08 결정적 검증의 세부 판정 기준

- 논리식은 Python의 단축 평가 규칙을 따른다. `and`는 처음 만난 거짓인 피연산자를, `or`는 처음 만난 참인 피연산자를 반환한다. 그 뒤의 식은 평가하지 않는다. 중간에 멈추지 않으면 마지막 값을 반환한다.
- 계산·단위 변환의 수치 비교는 큰 정수를 부동소수점으로 변환하지 않는다. 유한한 두 값의 절대 차이가 `0.000001` 미만일 때만 일치로 판정한다. 경계값은 불일치다. 소수 비교에는 계산 결과의 십진 표기와 주장 원문을 사용한다. 계산 단계에서 이미 발생한 부동소수점 오차는 남을 수 있다.
- 진법 변환은 정수만 지원한다. 숫자 입력 `10.0`은 정수로 처리하고 `10.5`처럼 소수 부분이 있으면 변환하지 않고 `weak_evidence`와 `check_passed=False`를 반환한다.
