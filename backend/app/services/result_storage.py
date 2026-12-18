"""Persist the evidence index and final response in one transaction."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.agents.schemas import FinalAnswerOutput
from app.models import (
    AIResponse,
    Claim,
    DeterministicCheck,
    Evidence,
    FinalResult,
    Question,
    Risk,
    SearchDocument,
    TrustScore,
)
from app.services.llm.base import LLMClient
from app.services.pipeline_common import build_claim_evidence_relations
from app.services.trust_score_calculator import ClaimScoreInput, calculate_model_score, calculate_trust_score


def save_result(
    db: Session,
    question: Question,
    judge_client: LLMClient,
    ai_responses: list[AIResponse],
    claims: list[Claim],
    deterministic_checks: list[DeterministicCheck],
    documents: list[SearchDocument],
    evidences: list[Evidence],
    risks: list[Risk],
    cross_review: dict,
    cross_review_mode: str,
    final_answer_output: FinalAnswerOutput,
    final_answer_mode: str,
    judge_attempts: int,
    fallback_notes: list[str],
    cited_support: set[UUID],
) -> None:

    claim_inputs = []
    evidence_quality_by_claim: dict = {}
    for evidence in evidences:
        if evidence.relation != "support" or evidence.id not in cited_support:
            continue
        evidence_quality_by_claim.setdefault(evidence.claim_id, []).append(
            float(evidence.source_quality_score)
        )

    for claim in claims:
        claim_inputs.append(
            ClaimScoreInput(
                importance=claim.importance,
                verification_status=claim.verification_status,
                deterministic_verified=(
                    claim.verification_mode == "deterministic" and claim.verification_status == "verified"
                ),
                evidence_source_quality=evidence_quality_by_claim.get(claim.id, []),
            )
        )

    contradiction_penalty = min(30.0, sum(float(r.penalty) for r in risks if r.risk_type == "contradiction"))
    risk_penalty = min(40.0, sum(float(r.penalty) for r in risks if r.risk_type != "contradiction"))
    score = calculate_trust_score(claim_inputs, contradiction_penalty, risk_penalty)

    claims_by_provider: dict[str, list[ClaimScoreInput]] = {}
    for claim, claim_input in zip(claims, claim_inputs, strict=False):
        for provider in claim.source_models or []:
            claims_by_provider.setdefault(provider, []).append(claim_input)

    for response in ai_responses:
        if response.status != "success":
            response.model_score_reason = "AI 응답 생성 실패"
            continue
        model_score, model_grade, reason = calculate_model_score(
            claims_by_provider.get(response.provider, [])
        )
        response.model_score = model_score
        response.model_grade = model_grade
        response.model_score_reason = reason
        response.model_score_detail = {"claim_count": len(claims_by_provider.get(response.provider, []))}
        db.add(response)

    db.add(
        TrustScore(
            question_id=question.id,
            evidence_support_score=score["evidence_support_score"],
            source_quality_score=score["source_quality_score"],
            consensus_score=score["consensus_score"],
            logic_score=score["logic_score"],
            freshness_score=score["freshness_score"],
            base_score=score["base_score"],
            contradiction_penalty=score["contradiction_penalty"],
            risk_penalty=score["risk_penalty"],
            total_score=score["total_score"],
            grade=score["grade"],
            score_reasons=score["score_reasons"],
            strengths=score["strengths"],
            deductions=score["deductions"],
            formula_version="2.0",
            calculation_detail=score["calculation_detail"],
        )
    )

    claim_distribution = {
        "verified": len([c for c in claims if c.verification_status == "verified"]),
        "weak_evidence": len([c for c in claims if c.verification_status == "weak_evidence"]),
        "unsupported": len([c for c in claims if c.verification_status == "unsupported"]),
        "contradicted": len([c for c in claims if c.verification_status == "contradicted"]),
    }
    claim_evidence_relations = build_claim_evidence_relations(claims, evidences)
    source_summary = {
        "total_documents": len(documents),
        "used_evidences": len(evidences),
        "web_documents": len([d for d in documents if d.source_type not in ("official", "government")]),
        "academic_papers": len([d for d in documents if d.source_type in ("academic", "paper")]),
        "technical_blogs": len([d for d in documents if d.source_type == "blog"]),
        "official_documents": len([d for d in documents if d.source_type == "official"]),
        "government_sources": len([d for d in documents if d.source_type == "government"]),
        "deterministic_checks": len(deterministic_checks),
    }

    fallback_reason = "; ".join(fallback_notes)[:2000] if fallback_notes else None

    db.add(
        FinalResult(
            question_id=question.id,
            summary=final_answer_output.summary,
            final_answer=final_answer_output.final_answer,
            cautions=final_answer_output.cautions
            + sorted(set(note.split(":")[0] for note in fallback_notes)),
            citations=[c if isinstance(c, dict) else c.model_dump() for c in final_answer_output.citations],
            key_issues=[
                mp.get("description", "") if isinstance(mp, dict) else mp
                for mp in cross_review.get("missing_points", [])
            ][:3],
            cross_review=cross_review,
            source_summary=source_summary,
            claim_distribution=claim_distribution,
            claim_evidence_relations=claim_evidence_relations,
            final_answer_mode=final_answer_mode,
            cross_review_mode=cross_review_mode,
            judge_provider=judge_client.provider,
            judge_model=judge_client.model_name,
            judge_attempts=judge_attempts,
            fallback_reason=fallback_reason,
        )
    )
    db.flush()
