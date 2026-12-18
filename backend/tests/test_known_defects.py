import pytest

from app.services.deterministic_verification import (
    safe_eval,
    run_check,
)
from app.services.hybrid_search import _cosine_similarity


# BUG-001: 논리식 단축 평가
def test_boolean_short_circuit():
    assert safe_eval("False and (1 / 0)") is False


# BUG-002: 큰 정수 비교 시 정밀도 손실
def test_large_integer_precision():
    result = run_check(
        check_type="calculator",
        input_expression="9007199254740992",
        ai_claimed_result="9007199254740993",
    )

    assert result.check_passed is False
    assert result.verification_status == "contradicted"


# BUG-003: 진법 변환에서 소수 입력 처리
def test_base_conversion_fractional_input():
    result = run_check(
        check_type="base_conversion",
        input_expression=None,
        ai_claimed_result="1010",
        value=10.5,
        from_base=10,
        to_base=2,
    )

    assert result.verification_status == "weak_evidence"
    assert result.check_passed is False


# BUG-005: 영벡터의 차원 불일치
def test_zero_vector_dimension_mismatch():
    with pytest.raises(ValueError):
        _cosine_similarity(
            [0, 0],
            [1, 2, 3],
        )