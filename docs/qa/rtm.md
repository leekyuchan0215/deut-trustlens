# 요구사항 추적표

[기능 요구사항](../requirements.md) 25개를 [케이스별 함수 목록](test-cases.md)과 연결했다. TC 번호 범위는 양 끝을 포함하며 각 행에서 대표 함수로 바로 이동할 수 있다. 여러 요구사항이 한 테스트를 공유하므로 행별 수를 합산하지 않는다.

**부분 검증 15개, 미검증 10개, 검증 완료 및 해당 없음 각 0개**다. 검증 완료는 요구사항의 정상·예외·환경 조건을 모두 직접 확인한 경우, 부분 검증은 일부 관찰값만 확인한 경우다. 직접 단언이 없으면 미검증, 제품에 적용되지 않으면 해당 없음으로 분류한다. 기존 수동 점검은 이 자동화 집계에서 제외했다.

| 요구사항 | TC · 대표 함수 | 수준 | 확인한 내용 | 결함 | 상태 | 남은 범위 |
|---|---|---|---|---|---|---|
| TL-01 질문 입력 | 62·63 [`test_refine_prompt_question_too_short`](../../backend/tests/test_refine_prompt.py#L14) | API | 한 글자·목적 오류 422 | — | 부분 검증 | 공백·상한·웹 입력 |
| TL-02 질문 분석과 구체화 | 61·64 [`test_refine_prompt_success`](../../backend/tests/test_refine_prompt.py#L1) | API | 비교·계산 분류와 개선 응답 | — | 부분 검증 | 원문 선택 UI·Real 장애 |
| TL-03 분석 접수 | 27·29·30 [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | API | 202 대기 및 Demo 거부 | — | 부분 검증 | 중복 409·동시 접수 |
| TL-04 Demo 모드 | 27·30~32 [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | API | 지원 계산·미지원 질문·상태 응답 | — | 부분 검증 | 나머지 예시·개선안 조합 |
| TL-05 Real 모드 | — | — | — | — | 미검증 | 실제 공급자와 설정 오류 |
| TL-06 다중 답변 | — | — | — | — | 미검증 | 모델별 응답·부분 및 전체 실패 |
| TL-07 주장 추출·통합 | 27 [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | API | 주장 존재·요약과 상세 건수 일치 | — | 부분 검증 | 병합 정확도·12개 상한·대체 경로 |
| TL-08 결정적 검증 | 01~26·27·57~59 [`test_safe_eval_arithmetic`](../../backend/tests/test_deterministic_verification.py#L28) | 단위·API | 식·변환·규칙·계산 기록 | [BUG-001~003](defect-report.md) | 부분 검증 | 온도 내부 방어 분기·근거 저장 전 조합 |
| TL-09 외부 근거 검색 | — | — | — | — | 미검증 | 외부 검색·타임아웃 |
| TL-10 문서 분할·임베딩 | — | — | — | — | 미검증 | 분할·해시·1536차원 생성과 저장 |
| TL-11 키워드 검색 | 43~46·49~50 [`test_keyword_case_insensitive`](../../backend/tests/test_hybrid_search_additional.py#L27) | 단위 | 중복어·공백·최대 점수 | — | 부분 검증 | 실제 SQL·질문 간 격리 |
| TL-12 벡터 검색 | 33~34·47~48·51~53·60 [`test_cosine_similarity`](../../backend/tests/test_hybrid_search.py#L29) | 단위 | 차원·영벡터·거리·최댓값 | [BUG-005](defect-report.md) | 부분 검증 | pgvector 실제 순위와 50건 한도 |
| TL-13 결합 검색 | 35~42·54~56 [`test_hybrid_score`](../../backend/tests/test_hybrid_search.py#L120) | 단위 | 가중합·정렬·중복·상한·누락 | [BUG-004](defect-report.md) | 부분 검증 | 실제 DB 후보 결합·호출부 전달값 |
| TL-14 근거 선정 | — | — | — | — | 미검증 | Judge의 ID 선택·중복 제거 |
| TL-15 주장 판정 | — | — | — | — | 미검증 | 인용과 판정 일관성·Judge 실패 |
| TL-16 교차 검토 | — | — | — | — | 미검증 | 모순·누락·검토 실패 |
| TL-17 위험 분석 | — | — | — | — | 미검증 | 위험 생성·중복 제거·감점 산출 |
| TL-18 Trust Score | 27·65~73 [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | 단위·API | 가중치·감점 적용·등급·모델 점수·응답 범위 | — | 부분 검증 | 저장 시 모델별 매핑·산식 버전 |
| TL-19 최종 답변 | — | — | — | — | 미검증 | 최종 문장·인용·대체 답변 |
| TL-20 진행 상태 | 27 [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | API | 완료 상태와 100% | — | 부분 검증 | 중간 단계·폴링·실패 중지 |
| TL-21 결과 조회 | 27~29 [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | API | 요약·상세 근거 구조·404·대기 409 | — | 부분 검증 | 실패 이력·화면 탭 |
| TL-22 분석 기록 | 27 [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | API | 목록에 생성 ID 존재 | — | 부분 검증 | 필터·정렬·페이지·점수 역전 |
| TL-23 재분석 | 27 [`test_full_mock_analysis_flow`](../../backend/tests/test_flow.py#L19) | API | 목적 변경·새 ID·원본 보존 | — | 부분 검증 | 없는 원본·실패 후 재시도·중복 |
| TL-24 중단 복구 | — | — | — | — | 미검증 | 재기동·DB 실행권·진행률 보존 |
| TL-25 오류 처리 | 28~30·32·62~63 [`test_result_not_found`](../../backend/tests/test_flow.py#L88) | API | 404·409·422 및 상태 저하 | — | 부분 검증 | 공급자·비동기 오류·민감 정보 차단 |

TC-27은 근거 목록의 자료형을 확인하지만 선정된 근거의 적절성까지 검사하지 않는다. TC-69는 주어진 감점의 적용을 확인한다. 위험을 탐지하고 감점 크기를 정하는 TL-17은 별도 검증이 필요하다.
