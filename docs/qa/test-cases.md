# 테스트 케이스 목록

[계획](test-plan.md) · [요구사항 추적표](rtm.md) · [실행 결과](test-summary-report.md)

pytest 수집 순서로 **9개 파일, 73개 함수, 170개 실행 항목**을 대조했다. TC는 함수 단위다. 여러 건인 행은 TC-01[01]처럼 함수 내 수집 순번을 1부터 붙인다. 예컨대 TC-01[02]는 `test_safe_eval_arithmetic[2 + 3 * 4-14]`다. [README](../../README.md)의 테스트 환경에서 `python -m pytest --collect-only -q -p no:cacheprovider`로 파일·함수와 대괄호 안의 실제 파라미터 ID를 확인한다. 함수 링크에서 해당 선언 바로 위 입력 표를 볼 수 있다.

통과 열은 이번 Windows 실행에서 통과한 개별 항목 수다. TL 번호는 [요구사항](../requirements.md)의 두 자리 번호다. 지지·반박·근거 부족은 각각 `verified`, `contradicted`, `weak_evidence`다. 단위 테스트는 함수 직접 호출, API는 세션 공용 TestClient와 분리된 Demo SQLite를 전제로 한다. 검색의 DB 응답과 후보는 테스트 대역이며 TC-49~53은 PostgreSQL 방언을 모의한다. 점수 입력은 테스트가 구성한 주장이다.


## 결정적 검증 · 23건

[test_deterministic_verification.py](../../backend/tests/test_deterministic_verification.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-01 | 08 | 산술 우선순위·거듭제곱|25×4, 괄호, 나눗셈, 음수, 2**64 → 100 등 지정값 | 단위·동등 분할 | [`test_safe_eval_arithmetic`](../../backend/tests/test_deterministic_verification.py#L28) | 6 |
| TC-02 | 08 | 예외 구분|2**65, 0 나눗셈, 미정의 이름, sum → ValueError, ZeroDivisionError 또는 UnsafeExpressionError | 단위·예외 | [`test_safe_eval_invalid_expression`](../../backend/tests/test_deterministic_verification.py#L46) | 4 |
| TC-03 | 08 | 단위 환산|1 km, 1 kg, 0°C → 1000 m, 1000 g, 32°F | 단위·동등 분할 | [`test_convert_unit`](../../backend/tests/test_deterministic_verification.py#L65) | 3 |
| TC-04 | 08 | 차원 불일치|m → kg 거부 | 단위·예외 | [`test_convert_unit_incompatible`](../../backend/tests/test_deterministic_verification.py#L70) | 1 |
| TC-05 | 08 | 진법 변환|이진 1010, 십진 255와 0 → 10, ff, 0 | 단위·동등 분할 | [`test_convert_base`](../../backend/tests/test_deterministic_verification.py#L87) | 3 |
| TC-06 | 08 | 진법 하한|1진수 거부 | 단위·경계값 | [`test_convert_base_invalid_range`](../../backend/tests/test_deterministic_verification.py#L92) | 1 |
| TC-07 | 08 | 계산 대조|25×4에 100/101 → 지지/반박, 신뢰도 100 | 단위·결정표 | [`test_run_check_calculator`](../../backend/tests/test_deterministic_verification.py#L108) | 2 |
| TC-08 | 08 | 계산 실패|10/0 → 근거 부족, 신뢰도 0 및 한계 | 단위·예외 | [`test_run_check_calculation_error`](../../backend/tests/test_deterministic_verification.py#L123) | 1 |
| TC-09 | 08 | 논리 대조|5>3에 true/unknown → 지지/근거 부족 | 단위·결정표 | [`test_run_check_logic`](../../backend/tests/test_deterministic_verification.py#L143) | 2 |

## 결정적 검증 확장 · 72건

[test_deterministic_verification_additional.py](../../backend/tests/test_deterministic_verification_additional.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-10 | 08 | 허용 연산|논리·연쇄 비교·반올림·절댓값·최대·최소·몫·나머지 → 지정값, True or (1/0)은 True | 단위·동등 분할 | [`test_additional_safe_eval`](../../backend/tests/test_deterministic_verification_additional.py#L34) | 14 |
| TC-11 | 08 | 변수 대입|x=5, y=4 → 곱 20 | 단위·동등 분할 | [`test_safe_eval_with_variables`](../../backend/tests/test_deterministic_verification_additional.py#L38) | 1 |
| TC-12 | 08 | 제한 문법|문자열, None, in/is, 리스트, 시프트, 메서드, 미완성 식 거부 | 단위·예외 | [`test_unsupported_expressions`](../../backend/tests/test_deterministic_verification_additional.py#L60) | 8 |
| TC-13 | 08 | 길이 상한|512자 → 265 | 단위·경계값 | [`test_expression_length_limit`](../../backend/tests/test_deterministic_verification_additional.py#L67) | 1 |
| TC-14 | 08 | 길이 초과|513자 → ValueError | 단위·경계값 | [`test_expression_length_exceeded`](../../backend/tests/test_deterministic_verification_additional.py#L74) | 1 |
| TC-15 | 08 | 환산 분기|부피·시간·온도·대문자·동일 단위 → 1 L, 120분, 0°C 등 | 단위·동등 분할 | [`test_additional_unit_conversion`](../../backend/tests/test_deterministic_verification_additional.py#L97) | 7 |
| TC-16 | 08 | 미등록 단위|입력/출력에 unknown → 거부 | 단위·예외 | [`test_unknown_unit`](../../backend/tests/test_deterministic_verification_additional.py#L112) | 2 |
| TC-17 | 08 | 형식 제한|소수 문자열, 음수, 빈 값, 37진수 거부 | 단위·예외 | [`test_invalid_base_input`](../../backend/tests/test_deterministic_verification_additional.py#L128) | 4 |
| TC-18 | 08 | 자릿값|이진 102 → ValueError | 단위·예외 | [`test_invalid_binary_digit`](../../backend/tests/test_deterministic_verification_additional.py#L135) | 1 |
| TC-19 | 08 | 절대 오차|1과 차이 0.0000009만 지지, 0.000001 이상·NaN·Infinity·문자·빈 값·None 반박 | 단위·경계값 | [`test_numeric_comparison_boundary`](../../backend/tests/test_deterministic_verification_additional.py#L155) | 8 |
| TC-20 | 08 | 불리언 비교|1<2와 true → 지지 | 단위·동등 분할 | [`test_boolean_result_comparison`](../../backend/tests/test_deterministic_verification_additional.py#L168) | 1 |
| TC-21 | 08 | 계산 유형|formula/safe_code_execution, x=5 → 제곱 25 지지 | 단위·동등 분할 | [`test_additional_calculation_types`](../../backend/tests/test_deterministic_verification_additional.py#L185) | 2 |
| TC-22 | 08 | 필수값·유형|식·변환 정보 누락 또는 미지원 유형 → 근거 부족, error 및 한계 | 단위·예외 | [`test_missing_verification_input`](../../backend/tests/test_deterministic_verification_additional.py#L211) | 6 |
| TC-23 | 08 | 단위 결과|1 kg에 1000/1 g → 지지/반박 | 단위·동등 분할 | [`test_unit_conversion_result`](../../backend/tests/test_deterministic_verification_additional.py#L234) | 2 |
| TC-24 | 08 | 진법 결과|10.0 또는 10에 1010/1001/None → 지지/반박/반박 | 단위·결정표 | [`test_base_conversion_result`](../../backend/tests/test_deterministic_verification_additional.py#L262) | 3 |
| TC-25 | 08 | 거짓 정규화|2>5에 false·거짓·0 지지, true 반박, None 근거 부족 | 단위·결정표 | [`test_false_logic_result`](../../backend/tests/test_deterministic_verification_additional.py#L293) | 5 |
| TC-26 | 08 | 규칙 분기|x=10에서 ≥10 및 >10 → 주장 일치/불일치 시 95, 미상·누락 시 근거 부족 0 | 단위·결정표 | [`test_rule_based_verification`](../../backend/tests/test_deterministic_verification_additional.py#L320) | 6 |

## 분석 흐름 · 4건

[test_flow.py](../../backend/tests/test_flow.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-27 | 03·04·07·08·18·20~23 | 분석 생명주기|25×4 → 202 queued, 완료 100%, 요약·상세 주장 수 일치, 독립 검증 통과, 근거 구조·기록 확인, 목적 변경 재분석 후 새 ID와 원본 목적·점수 보존 | API·시나리오 | [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | 1 |
| TC-28 | 21·25 | 없는 결과|미등록 ID → 404 QUESTION_NOT_FOUND | API·예외 | [`test_result_not_found`](../../backend/tests/test_flow.py#L88) | 1 |
| TC-29 | 03·21·25 | 대기 중 조회|파이프라인 대체 후 25×4 접수 → 202, 조회 409 RESULT_NOT_READY | API·예외 | [`test_result_not_ready`](../../backend/tests/test_flow.py#L94) | 1 |
| TC-30 | 03·04·25 | Demo 제한|테스트용 질문입니다 → 422 DEMO_UNSUPPORTED | API·예외 | [`test_demo_unsupported_question`](../../backend/tests/test_flow.py#L141) | 1 |

## 서비스 상태 · 2건

[test_health.py](../../backend/tests/test_health.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-31 | 04 | 상태 정상|SQLite 연결 → 200 ok, mock 활성·pgvector 비활성 | API·동등 분할 | [`test_health_demo_sqlite`](../../backend/tests/test_health.py#L1) | 1 |
| TC-32 | 04·25 | 연결 실패|연결 확인을 False로 대체 → 200 degraded, 연결·pgvector 비활성 | API·예외 | [`test_health_database_disconnected`](../../backend/tests/test_health.py#L16) | 1 |

## 결합 검색 · 17건

[test_hybrid_search.py](../../backend/tests/test_hybrid_search.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-33 | 12 | 코사인 범위|동일·직교·반대·영벡터 등 → 지정 유사도, 0~1 | 단위·동등 분할 | [`test_cosine_similarity`](../../backend/tests/test_hybrid_search.py#L29) | 6 |
| TC-34 | 12 | 차원 불일치|길이 2와 3 → ValueError | 단위·경계값 | [`test_cosine_dimension_mismatch`](../../backend/tests/test_hybrid_search.py#L36) | 1 |
| TC-35 | 13 | 가중합|0.8/0.5, 키워드 또는 벡터만 1 → 0.68, 0.6, 0.4 | 단위·결정표 | [`test_hybrid_score`](../../backend/tests/test_hybrid_search.py#L120) | 3 |
| TC-36 | 13 | 빈 후보|두 점수 집합이 비면 빈 목록 | 단위·동등 분할 | [`test_search_no_candidates`](../../backend/tests/test_hybrid_search.py#L139) | 1 |
| TC-37 | 13 | 점수 정렬|세 문서 → b, c, a 순 | 단위·동등 분할 | [`test_search_score_order`](../../backend/tests/test_hybrid_search.py#L154) | 1 |
| TC-38 | 13 | 문서 중복|동일 문서 복수 청크 → 두 문서, 첫 문서 청크 1 | 단위·동등 분할 | [`test_search_document_deduplication`](../../backend/tests/test_hybrid_search.py#L176) | 1 |
| TC-39 | 13 | URL 동점|동점 문서 → URL 오름차순 | 단위·동등 분할 | [`test_search_tie_break_url`](../../backend/tests/test_hybrid_search.py#L196) | 1 |
| TC-40 | 13 | 청크 동점|동일 문서 동점 → 청크 1만 유지 | 단위·동등 분할 | [`test_search_tie_break_chunk_index`](../../backend/tests/test_hybrid_search.py#L212) | 1 |
| TC-41 | 13 | 양수 상한|10건 중 5건 요청 → 5건 | 단위·경계값 | [`test_search_top_k`](../../backend/tests/test_hybrid_search.py#L230) | 1 |
| TC-42 | 13 | 0 상한|후보 1건, top_k=0 → 빈 목록 | 단위·경계값 | [`test_search_top_k_zero`](../../backend/tests/test_hybrid_search.py#L247) | 1 |

## 검색 분기 · 20건

[test_hybrid_search_additional.py](../../backend/tests/test_hybrid_search_additional.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-43 | 11 | 대소문자|PYTHON 검색 → 1.0 | 단위·동등 분할 | [`test_keyword_case_insensitive`](../../backend/tests/test_hybrid_search_additional.py#L27) | 1 |
| TC-44 | 11 | 중복어|중복 포함 질의 → 0.5 | 단위·동등 분할 | [`test_duplicate_keywords`](../../backend/tests/test_hybrid_search_additional.py#L42) | 1 |
| TC-45 | 11 | 빈 질의|빈 배열·빈 문자열·공백 → 빈 맵 | 단위·동등 분할 | [`test_empty_keyword_queries`](../../backend/tests/test_hybrid_search_additional.py#L60) | 3 |
| TC-46 | 11 | 미일치|Java 미포함 → 빈 맵 | 단위·동등 분할 | [`test_no_keyword_match`](../../backend/tests/test_hybrid_search_additional.py#L76) | 1 |
| TC-47 | 12 | 질의 벡터 누락|빈 배열 → 빈 맵, execute 미호출 | 단위·예외 | [`test_empty_query_embeddings`](../../backend/tests/test_hybrid_search_additional.py#L92) | 1 |
| TC-48 | 12 | 복수 벡터|동일 청크 → 최대 1.0 | 단위·동등 분할 | [`test_multiple_embeddings_select_max`](../../backend/tests/test_hybrid_search_additional.py#L102) | 1 |
| TC-49 | 11 | 키워드 집계|반복 청크 → 청크별 최대 0.8, 0.5 | 단위·동등 분할 | [`test_postgres_keyword_max_score`](../../backend/tests/test_hybrid_search_additional.py#L119) | 1 |
| TC-50 | 11 | 공백어|공백 검색 → 빈 맵 | 단위·동등 분할 | [`test_postgres_blank_keywords`](../../backend/tests/test_hybrid_search_additional.py#L155) | 1 |
| TC-51 | 12 | 거리 환산|거리 0/0.3/1/2 → 1/0.7/0/0 | 단위·경계값 | [`test_postgres_vector_similarity`](../../backend/tests/test_hybrid_search_additional.py#L174) | 4 |
| TC-52 | 12 | 거리 누락|NULL → 0 | 단위·예외 | [`test_postgres_null_distance`](../../backend/tests/test_hybrid_search_additional.py#L193) | 1 |
| TC-53 | 12 | 벡터 집계|복수 거리 → 최대 유사도 0.8 | 단위·동등 분할 | [`test_postgres_vector_max_score`](../../backend/tests/test_hybrid_search_additional.py#L210) | 1 |
| TC-54 | 13 | 청크 누락|점수만 있고 청크 없음 → 빈 목록 | 단위·예외 | [`test_missing_chunk`](../../backend/tests/test_hybrid_search_additional.py#L234) | 1 |
| TC-55 | 13 | 문서 누락|청크의 원문 없음 → 빈 목록 | 단위·예외 | [`test_missing_document`](../../backend/tests/test_hybrid_search_additional.py#L258) | 1 |
| TC-56 | 13 | 음수 상한|−1, −100 → 빈 목록 및 DB 호출 없음 | 단위·경계값 | [`test_negative_top_k`](../../backend/tests/test_hybrid_search_additional.py#L297) | 2 |

## 결함 회귀 · 4건

[test_known_defects.py](../../backend/tests/test_known_defects.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-57 | 08 | 단축 평가|False and (1/0) → False | 단위·동등 분할 | [`test_boolean_short_circuit`](../../backend/tests/test_known_defects.py#L11) | 1 |
| TC-58 | 08 | 큰 정수|2⁵³과 그 다음 정수 → 반박 | 단위·경계값 | [`test_large_integer_precision`](../../backend/tests/test_known_defects.py#L16) | 1 |
| TC-59 | 08 | 소수 절삭 방지|10.5에 이진 1010 → 근거 부족 | 단위·예외 | [`test_base_conversion_fractional_input`](../../backend/tests/test_known_defects.py#L28) | 1 |
| TC-60 | 12 | 영벡터 차원|[0,0]과 [1,2,3] → ValueError | 단위·예외 | [`test_zero_vector_dimension_mismatch`](../../backend/tests/test_known_defects.py#L43) | 1 |

## 질문 구체화 · 4건

[test_refine_prompt.py](../../backend/tests/test_refine_prompt.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-61 | 02 | 비교 질문|RAG와 Fine-tuning → 200 comparison/mixed, MOCK 개선문·키워드 | API·동등 분할 | [`test_refine_prompt_success`](../../backend/tests/test_refine_prompt.py#L1) | 1 |
| TC-62 | 01·25 | 길이 하한 미달|a → 422 | API·경계값 | [`test_refine_prompt_question_too_short`](../../backend/tests/test_refine_prompt.py#L14) | 1 |
| TC-63 | 01·25 | 목적 열거형|not_a_real_purpose → 422 | API·예외 | [`test_refine_prompt_invalid_answer_purpose`](../../backend/tests/test_refine_prompt.py#L22) | 1 |
| TC-64 | 02 | 계산 분류|25×4 → 200 calculation/deterministic | API·동등 분할 | [`test_refine_prompt_calculation_detection`](../../backend/tests/test_refine_prompt.py#L30) | 1 |

## 점수 산식 · 24건

[test_trust_score_calculator.py](../../backend/tests/test_trust_score_calculator.py)

| TC | TL | 목적 | 입력·조건 → 기대 결과 | 수준·기법 | 함수 | 통과 |
|---|---|---|---|---|---|---:|
| TC-65 | 18 | 전부 지지|두 주장 지지 → 100, 매우 높음 | 단위·동등 분할 | [`test_all_claims_verified`](../../backend/tests/test_trust_score_calculator.py#L29) | 1 |
| TC-66 | 18 | 전부 반박|반박 1건 → 0, 매우 낮음 | 단위·동등 분할 | [`test_all_claims_contradicted`](../../backend/tests/test_trust_score_calculator.py#L37) | 1 |
| TC-67 | 18 | 중요도|핵심/보조 지지 위치 교환 → 66.67/33.33 | 단위·결정표 | [`test_claim_importance_weight`](../../backend/tests/test_trust_score_calculator.py#L56) | 2 |
| TC-68 | 18 | 출처 품질|지지도 100, 품질 80/90 → 97/98.5 | 단위·동등 분할 | [`test_source_quality`](../../backend/tests/test_trust_score_calculator.py#L78) | 2 |
| TC-69 | 18 | 감점 하한|감점 쌍 (30,0)/(30,20)/(80,50) → 70/50/0 | 단위·결정표 | [`test_score_penalties`](../../backend/tests/test_trust_score_calculator.py#L105) | 3 |
| TC-70 | 18 | 평가 불가|빈 목록·근거 부족·지지 근거 없는 verified → 평가 수 0, 평가 불가 | 단위·결정표 | [`test_unevaluable_claims`](../../backend/tests/test_trust_score_calculator.py#L136) | 3 |
| TC-71 | 18 | 모델 지지|지지 주장 → 100, 매우 높음, 사유 존재 | 단위·동등 분할 | [`test_model_score_verified`](../../backend/tests/test_trust_score_calculator.py#L145) | 1 |
| TC-72 | 18 | 모델 평가 불가|평가 대상 없음 → None, 평가 불가 | 단위·동등 분할 | [`test_model_score_unavailable`](../../backend/tests/test_trust_score_calculator.py#L155) | 1 |
| TC-73 | 18 | 등급 경계|0·100 및 35/55/75/90 직전과 경계 → 매우 낮음부터 매우 높음까지 구간 일치 | 단위·경계값 | [`test_grade_boundaries`](../../backend/tests/test_trust_score_calculator.py#L179) | 10 |
