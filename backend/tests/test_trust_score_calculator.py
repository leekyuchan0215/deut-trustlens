
import pytest

from app.services.trust_score_calculator import (
    ClaimScoreInput,
    calculate_trust_score,
    calculate_model_score,
    grade_for_score,
)


# 테스트용 주장 생성 함수
def make_claim(
    importance="core",
    status="verified",
    deterministic=True,
    qualities=None,
):
    return ClaimScoreInput(
        importance=importance,
        verification_status=status,
        deterministic_verified=deterministic,
        evidence_source_quality=qualities or [],
    )


# 1. 기본 점수 계산

def test_all_claims_verified():
    claims = [make_claim(), make_claim()]
    result = calculate_trust_score(claims)

    assert result["total_score"] == 100
    assert result["grade"] == "신뢰도 매우 높음"


def test_all_claims_contradicted():
    claims = [
        make_claim(status="contradicted", deterministic=False)
    ]
    result = calculate_trust_score(claims)

    assert result["total_score"] == 0
    assert result["grade"] == "신뢰도 매우 낮음"


# 2. 주장 중요도 가중치

@pytest.mark.parametrize(
    "core_status, supplementary_status, expected",
    [
        ("verified", "contradicted", 66.67),
        ("contradicted", "verified", 33.33),
    ],
)
def test_claim_importance_weight(
    core_status, supplementary_status, expected
):
    claims = [
        make_claim("core", core_status),
        make_claim("supplementary", supplementary_status),
    ]

    result = calculate_trust_score(claims)

    assert result["total_score"] == pytest.approx(expected)


# 3. 출처 품질 점수

@pytest.mark.parametrize(
    "qualities, expected_quality, expected_total",
    [
        ([80], 80, 97),
        ([30, 90, 60], 90, 98.5),
    ],
)
def test_source_quality(
    qualities, expected_quality, expected_total
):
    claims = [
        make_claim(
            deterministic=False,
            qualities=qualities,
        )
    ]

    result = calculate_trust_score(claims)

    assert result["evidence_support_score"] == 100
    assert result["source_quality_score"] == expected_quality
    assert result["total_score"] == pytest.approx(expected_total)


# 4. 모순 및 위험 감점

@pytest.mark.parametrize(
    "contradiction, risk, expected",
    [
        (30, 0, 70),
        (30, 20, 50),
        (80, 50, 0),
    ],
)
def test_score_penalties(contradiction, risk, expected):
    result = calculate_trust_score(
        [make_claim()],
        contradiction_penalty=contradiction,
        risk_penalty=risk,
    )

    assert result["total_score"] == expected
    assert 0 <= result["total_score"] <= 100


# 5. 평가 불가 상태

@pytest.mark.parametrize(
    "claims",
    [
        [],
        [
            make_claim(
                status="weak_evidence",
                deterministic=False,
            )
        ],
        [
            make_claim(
                status="verified",
                deterministic=False,
            )
        ],
    ],
)
def test_unevaluable_claims(claims):
    result = calculate_trust_score(claims)

    assert result["grade"] == "평가 불가"
    assert result["calculation_detail"]["evaluated"] == 0


# 6. 모델별 점수 계산

def test_model_score_verified():
    score, grade, reason = calculate_model_score(
        [make_claim()]
    )

    assert score == 100
    assert grade == "신뢰도 매우 높음"
    assert reason


def test_model_score_unavailable():
    score, grade, reason = calculate_model_score([])

    assert score is None
    assert grade == "평가 불가"


# 7. 등급 경계값 분석

@pytest.mark.parametrize(
    "score, expected_grade",
    [
        (0, "신뢰도 매우 낮음"),
        (34.99, "신뢰도 매우 낮음"),
        (35, "신뢰도 낮음"),
        (54.99, "신뢰도 낮음"),
        (55, "신뢰도 보통"),
        (74.99, "신뢰도 보통"),
        (75, "신뢰도 높음"),
        (89.99, "신뢰도 높음"),
        (90, "신뢰도 매우 높음"),
        (100, "신뢰도 매우 높음"),
    ],
)
def test_grade_boundaries(score, expected_grade):
    assert grade_for_score(score) == expected_grade
