
import pytest

from app.services.deterministic_verification import (
    UnsafeExpressionError,
    safe_eval,
    convert_unit,
    convert_base,
    run_check,
)


# ==========================================
# 1. 수식 계산 테스트
# ==========================================

@pytest.mark.parametrize(
    "expression, expected",
    [
        ("25 * 4", 100),
        ("2 + 3 * 4", 14),
        ("(2 + 3) * 4", 20),
        ("10 / 4", 2.5),
        ("-5 + 3", -2),
        ("2 ** 64", 18446744073709551616),
    ],
)
def test_safe_eval_arithmetic(expression, expected):
    result = safe_eval(expression)
    assert result == expected


# ==========================================
# 2. 예외 처리 및 경계값 테스트
# ==========================================

@pytest.mark.parametrize(
    "expression, expected_exception",
    [
        ("2 ** 65", ValueError),
        ("10 / 0", ZeroDivisionError),
        ("unknown + 1", UnsafeExpressionError),
        ("sum(1, 2)", UnsafeExpressionError),
    ],
)
def test_safe_eval_invalid_expression(
    expression, expected_exception
):
    with pytest.raises(expected_exception):
        safe_eval(expression)


# ==========================================
# 3. 단위 변환 테스트
# ==========================================

@pytest.mark.parametrize(
    "value, from_unit, to_unit, expected",
    [
        (1, "km", "m", 1000),
        (1, "kg", "g", 1000),
        (0, "c", "f", 32),
    ],
)
def test_convert_unit(value, from_unit, to_unit, expected):
    result = convert_unit(value, from_unit, to_unit)
    assert result == pytest.approx(expected)


def test_convert_unit_incompatible():
    with pytest.raises(UnsafeExpressionError):
        convert_unit(1, "m", "kg")


# ==========================================
# 4. 진법 변환 테스트
# ==========================================

@pytest.mark.parametrize(
    "value, from_base, to_base, expected",
    [
        ("1010", 2, 10, "10"),
        ("255", 10, 16, "ff"),
        ("0", 10, 2, "0"),
    ],
)
def test_convert_base(value, from_base, to_base, expected):
    result = convert_base(value, from_base, to_base)
    assert result == expected


def test_convert_base_invalid_range():
    with pytest.raises(UnsafeExpressionError):
        convert_base("10", 1, 10)


# ==========================================
# 5. AI 주장 검증 테스트
# ==========================================

@pytest.mark.parametrize(
    "claimed, expected_status, expected_passed",
    [
        ("100", "verified", True),
        ("101", "contradicted", False),
    ],
)
def test_run_check_calculator(
    claimed, expected_status, expected_passed
):
    result = run_check(
        check_type="calculator",
        input_expression="25 * 4",
        ai_claimed_result=claimed,
    )

    assert result.expected_result == "100"
    assert result.verification_status == expected_status
    assert result.check_passed is expected_passed
    assert result.verification_confidence == 100.0


def test_run_check_calculation_error():
    result = run_check(
        check_type="calculator",
        input_expression="10 / 0",
        ai_claimed_result="0",
    )

    assert result.verification_status == "weak_evidence"
    assert result.check_passed is False
    assert result.verification_confidence == 0.0
    assert result.limitations


@pytest.mark.parametrize(
    "claimed, expected_status, expected_passed",
    [
        ("true", "verified", True),
        ("unknown", "weak_evidence", False),
    ],
)
def test_run_check_logic(
    claimed, expected_status, expected_passed
):
    result = run_check(
        check_type="logic_evaluation",
        input_expression="5 > 3",
        ai_claimed_result=claimed,
    )

    assert result.expected_result == "true"
    assert result.verification_status == expected_status
    assert result.check_passed is expected_passed
