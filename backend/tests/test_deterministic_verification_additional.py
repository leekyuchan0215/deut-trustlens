
import pytest

from app.services.deterministic_verification import (
    UnsafeExpressionError,
    safe_eval,
    convert_unit,
    convert_base,
    run_check,
)


# 1. 논리 연산 및 허용 함수 검증

@pytest.mark.parametrize(
    "expression, expected",
    [
        ("True or False", True),
        ("False or False or 7", 7),
        ("True and 5", 5),
        ("True and False", False),
        ("True or (1 / 0)", True),
        ("1 < 2 < 3", True),
        ("3 < 2 < 1", False),
        ("not True", False),
        ("round(3.14159, 2)", 3.14),
        ("abs(-10)", 10),
        ("max(1, 2, 3)", 3),
        ("min(1, 2, 3)", 1),
        ("10 // 3", 3),
        ("10 % 3", 1),
    ],
)
def test_additional_safe_eval(expression, expected):
    assert safe_eval(expression) == expected


def test_safe_eval_with_variables():
    assert safe_eval(
        "x * y",
        {"x": 5, "y": 4},
    ) == 20


# 2. 허용되지 않는 표현식 및 예외 처리

@pytest.mark.parametrize(
    "expression",
    [
        "'hello'",
        "None",
        "1 in [1, 2]",
        "1 is 1",
        "[1, 2, 3]",
        "2 << 3",
        "object.method()",
        "1 +",
    ],
)
def test_unsupported_expressions(expression):
    with pytest.raises(UnsafeExpressionError):
        safe_eval(expression)


# 3. 수식 길이 경계값 분석

def test_expression_length_limit():
    expression = "1+" * 255 + "10"

    assert len(expression) == 512
    assert safe_eval(expression) == 265


def test_expression_length_exceeded():
    expression = "1+" * 256 + "1"

    assert len(expression) == 513

    with pytest.raises(ValueError):
        safe_eval(expression)


# 4. 단위 변환

@pytest.mark.parametrize(
    "value, from_unit, to_unit, expected",
    [
        (1000, "ml", "l", 1),
        (2, "hr", "min", 120),
        (32, "f", "c", 0),
        (273.15, "k", "c", 0),
        (0, "c", "k", 273.15),
        (1, "KM", "M", 1000),
        (100, "celsius", "celsius", 100),
    ],
)
def test_additional_unit_conversion(
    value, from_unit, to_unit, expected
):
    assert convert_unit(
        value, from_unit, to_unit
    ) == pytest.approx(expected)


@pytest.mark.parametrize(
    "from_unit, to_unit",
    [
        ("unknown", "m"),
        ("m", "unknown"),
    ],
)
def test_unknown_unit(from_unit, to_unit):
    with pytest.raises(UnsafeExpressionError):
        convert_unit(1, from_unit, to_unit)


# 5. 진법 변환

@pytest.mark.parametrize(
    "value, from_base, to_base",
    [
        ("10.5", 10, 2),
        ("-10", 10, 2),
        ("", 10, 2),
        ("10", 10, 37),
    ],
)
def test_invalid_base_input(
    value, from_base, to_base
):
    with pytest.raises(UnsafeExpressionError):
        convert_base(value, from_base, to_base)


def test_invalid_binary_digit():
    with pytest.raises(ValueError):
        convert_base("102", 2, 10)


# 6. 수치 비교 허용 오차 경계값

@pytest.mark.parametrize(
    "claimed, status",
    [
        ("1.0000009", "verified"),
        ("1.000001", "contradicted"),
        ("1.0000011", "contradicted"),
        ("NaN", "contradicted"),
        ("Infinity", "contradicted"),
        ("unknown", "contradicted"),
        ("", "contradicted"),
        (None, "contradicted"),
    ],
)
def test_numeric_comparison_boundary(claimed, status):
    result = run_check(
        check_type="calculator",
        input_expression="1",
        ai_claimed_result=claimed,
    )

    assert result.verification_status == status
    assert result.check_passed is (
        status == "verified"
    )


def test_boolean_result_comparison():
    result = run_check(
        check_type="calculator",
        input_expression="1 < 2",
        ai_claimed_result="true",
    )

    assert result.check_passed is True
    assert result.verification_status == "verified"


# 7. 수식 검증 유형

@pytest.mark.parametrize(
    "check_type",
    ["formula", "safe_code_execution"],
)
def test_additional_calculation_types(check_type):
    result = run_check(
        check_type=check_type,
        input_expression="x ** 2",
        ai_claimed_result="25",
        variables={"x": 5},
    )

    assert result.expected_result == "25"
    assert result.check_passed is True
    assert result.verification_status == "verified"


# 8. 검증에 필요한 필수 입력 누락

@pytest.mark.parametrize(
    "check_type",
    [
        "calculator",
        "logic_evaluation",
        "unit_conversion",
        "base_conversion",
        "rule_based",
        "unsupported_type",
    ],
)
def test_missing_verification_input(check_type):
    result = run_check(
        check_type=check_type,
        input_expression=None,
        ai_claimed_result=None,
    )

    assert result.check_passed is False
    assert result.verification_status == "weak_evidence"
    assert result.verification_confidence == 0.0
    assert result.execution_detail["engine"] == "error"
    assert result.limitations


# 9. 단위 변환 검증 결과

@pytest.mark.parametrize(
    "claimed, status",
    [
        ("1000", "verified"),
        ("1", "contradicted"),
    ],
)
def test_unit_conversion_result(claimed, status):
    result = run_check(
        check_type="unit_conversion",
        input_expression=None,
        ai_claimed_result=claimed,
        value=1,
        from_unit="kg",
        to_unit="g",
    )

    assert result.expected_result == "1000"
    assert result.verification_status == status
    assert result.check_passed is (
        status == "verified"
    )
    assert result.verification_confidence == 100.0


# 10. 진법 변환 검증 결과

@pytest.mark.parametrize(
    "value, claimed, status",
    [
        (10.0, "1010", "verified"),
        (10, "1001", "contradicted"),
        (10, None, "contradicted"),
    ],
)
def test_base_conversion_result(
    value, claimed, status
):
    result = run_check(
        check_type="base_conversion",
        input_expression=None,
        ai_claimed_result=claimed,
        value=value,
        from_base=10,
        to_base=2,
    )

    assert result.expected_result == "1010"
    assert result.verification_status == status
    assert result.check_passed is (
        status == "verified"
    )


# 11. 논리값 정규화

@pytest.mark.parametrize(
    "claimed, status",
    [
        ("false", "verified"),
        ("거짓", "verified"),
        ("0", "verified"),
        ("true", "contradicted"),
        (None, "weak_evidence"),
    ],
)
def test_false_logic_result(claimed, status):
    result = run_check(
        check_type="logic_evaluation",
        input_expression="2 > 5",
        ai_claimed_result=claimed,
    )

    assert result.expected_result == "false"
    assert result.verification_status == status
    assert result.check_passed is (
        status == "verified"
    )


# 12. 규칙 기반 검증

@pytest.mark.parametrize(
    "expression, claimed, expected, status, confidence",
    [
        ("x >= 10", "true", "true", "verified", 95.0),
        ("x >= 10", "false", "true", "contradicted", 95.0),
        ("x > 10", "false", "false", "verified", 95.0),
        ("x > 10", "true", "false", "contradicted", 95.0),
        ("x >= 10", "unknown", "true", "weak_evidence", 0.0),
        ("x >= 10", None, "true", "weak_evidence", 0.0),
    ],
)
def test_rule_based_verification(
    expression,
    claimed,
    expected,
    status,
    confidence,
):
    result = run_check(
        check_type="rule_based",
        input_expression=expression,
        ai_claimed_result=claimed,
        variables={"x": 10},
    )

    assert result.expected_result == expected
    assert result.verification_status == status
    assert result.verification_confidence == confidence
    assert result.check_passed is (
        status == "verified"
    )

    if status == "weak_evidence":
        assert result.limitations
