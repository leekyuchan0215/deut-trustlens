# 결함 보고서

Windows Python 3.12.10, pytest 8.3.4, Demo / SQLite에서 확인한 제품 결함 5건이다. 아래 회귀 함수는 DB 실데이터 없이 실행되며 BUG-004는 후보를 주입한다. 수정 전 결과는 소유자의 기존 기록에 근거한다. 이번 실행은 수정된 버전을 검증했다.

[테스트 환경](../../README.md#qa-실행)을 준비하고 backend에서 `python -m pytest -v -p no:cacheprovider tests/test_known_defects.py tests/test_hybrid_search.py::test_search_top_k_zero`로 다섯 함수를 선택할 수 있다. 각 행의 조건을 구성해 함수를 호출하고 반환값 또는 예외를 확인한다.

| 결함 · 요구사항 | 사전 조건과 재현 절차 | 수정 전 관찰 | 기대 및 수정 후 확인 | 회귀 테스트 · 현재 상태 |
|---|---|---|---|---|
| BUG-001 단축 평가 · TL-08 | safe_eval에 `False and (1 / 0)` 전달 | ZeroDivisionError | False 반환 | TC-57 [`test_boolean_short_circuit`](../../backend/tests/test_known_defects.py#L11) 통과 · 수정 확인 |
| BUG-002 정수 정밀도 · TL-08 | calculator에서 식 9007199254740992와 주장 9007199254740993 비교 | verified | contradicted, 통과 여부 False | TC-58 [`test_large_integer_precision`](../../backend/tests/test_known_defects.py#L16) 통과 · 수정 확인 |
| BUG-003 소수 절삭 · TL-08 | base_conversion에 10.5, 10→2진수, 주장 1010 전달 | 10으로 절삭해 verified | weak_evidence, 통과 여부 False | TC-59 [`test_base_conversion_fractional_input`](../../backend/tests/test_known_defects.py#L28) 통과 · 수정 확인 |
| BUG-004 결과 상한 · TL-13 | 문서 1개에 키워드 0.8·벡터 0.5를 주입하고 top_k=0으로 검색 | 1건 반환 | 빈 목록 | TC-42 [`test_search_top_k_zero`](../../backend/tests/test_hybrid_search.py#L247) 통과 · 수정 확인 |
| BUG-005 차원 검사 · TL-12 | 코사인 함수에 [0, 0], [1, 2, 3] 전달 | 유사도 0 | ValueError | TC-60 [`test_zero_vector_dimension_mismatch`](../../backend/tests/test_known_defects.py#L43) 통과 · 수정 확인 |

## 원인과 수정 위치

| ID | 원인 | 수정 |
|---|---|---|
| BUG-001 | 피연산자 목록을 미리 계산해 불필요한 나눗셈 실행 | [_eval_node](../../backend/app/services/deterministic_verification.py#L69)에서 결과를 결정한 피연산자에서 평가를 멈춘다. |
| BUG-002 | float 변환 중 인접한 큰 정수가 같은 값으로 반올림됨 | [_results_match](../../backend/app/services/deterministic_verification.py#L239)에서 정수를 그대로 Decimal로 변환하고 절대 차이 10⁻⁶ 미만 기준을 유지한다. |
| BUG-003 | 문자열을 소수점에서 잘라 입력값 변경 | [run_check](../../backend/app/services/deterministic_verification.py#L370)에서 정수 여부를 먼저 확인해 비정수 변환을 거부한다. |
| BUG-004 | 첫 결과를 추가한 후 상한 검사 | [search](../../backend/app/services/hybrid_search.py#L113)에서 0 이하이면 조회 전에 반환한다. TC-56은 음수에서 DB 미호출도 확인한다. |
| BUG-005 | 영벡터의 조기 반환이 길이 검사를 우회 | [_cosine_similarity](../../backend/app/services/hybrid_search.py#L62)에서 차원부터 비교한다. |

## 제품 결함 집계에서 제외한 사례

- 초기 8건 중 2건은 지원하지 않는 Demo 질문으로 미완료 상태를 만들려 한 조건과 SQLite에서 pgvector 활성화를 기대한 조건이 문제였다. 현재 TC-29는 지원 질문으로 작업을 보류하고, TC-30은 미지원 질문을 별도로 확인한다. TC-31은 SQLite에서 pgvector 비활성을 확인한다.
- 음수 상한 검증 과정의 MagicMock 호출 기록에는 방언을 지정할 때의 `get_bind()`도 포함됐다. 현재 [sqlite_db 준비 코드](../../backend/tests/test_hybrid_search_additional.py#L12)는 설정 직후 `reset_mock()`으로 준비 호출을 분리한다. 이 문제는 테스트 준비 절차에 속한다.
