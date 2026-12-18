"""Evidence coverage index. No network, settings or database access."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ClaimScoreInput:
    importance: str
    verification_status: str
    deterministic_verified: bool
    evidence_source_quality: list[float]


def grade_for_score(score: float) -> str:
    if score >= 90:
        return "신뢰도 매우 높음"
    if score >= 75:
        return "신뢰도 높음"
    if score >= 55:
        return "신뢰도 보통"
    if score >= 35:
        return "신뢰도 낮음"
    return "신뢰도 매우 낮음"


def calculate_trust_score(
    claims: list[ClaimScoreInput], contradiction_penalty: float = 0, risk_penalty: float = 0
) -> dict:
    weight = support = quality = 0.0
    evaluated = 0
    for claim in claims:
        w = 2 if claim.importance == "core" else 1
        weight += w
        if claim.verification_status == "contradicted":
            evaluated += 1
        elif claim.verification_status == "verified" and (
            claim.deterministic_verified or claim.evidence_source_quality
        ):
            evaluated += 1
            support += w
            quality += w * (100 if claim.deterministic_verified else max(claim.evidence_source_quality))
    evidence = round(100 * support / (weight or 1), 2)
    source = round(quality / (weight or 1), 2)
    base = round(0.85 * evidence + 0.15 * source, 2)
    total = round(max(0, min(100, base - contradiction_penalty - risk_penalty)), 2)
    reason = f"전체 {len(claims)}개 중 지지·모순 판정 {evaluated}개. 핵심 2, 보조 1로 가중합니다."
    return dict(
        evidence_support_score=evidence,
        source_quality_score=source,
        consensus_score=0,
        logic_score=0,
        freshness_score=0,
        base_score=base,
        contradiction_penalty=contradiction_penalty,
        risk_penalty=risk_penalty,
        total_score=total,
        grade=grade_for_score(total) if evaluated else "평가 불가",
        score_reasons={
            "evidence_support": {"score": evidence, "reason": reason},
            "source_quality": {
                "score": source,
                "reason": "검증된 주장별 최고 지지 출처 품질을 전체 가중치로 나눕니다.",
            },
        },
        strengths=[],
        deductions=[f"판정 불충분 {len(claims) - evaluated}개"] if evaluated < len(claims) else [],
        calculation_detail={
            "evaluated": evaluated,
            "claims": len(claims),
            "weights": {"evidence": 0.85, "source": 0.15},
        },
    )


def calculate_model_score(claims: list[ClaimScoreInput]) -> tuple[float | None, str, str]:
    result = calculate_trust_score(claims)
    return (
        result["total_score"] if result["calculation_detail"]["evaluated"] else None,
        result["grade"],
        result["score_reasons"]["evidence_support"]["reason"],
    )
