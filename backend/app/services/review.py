"""Cross-review, risk assessment and answer synthesis."""

import uuid

from sqlalchemy.orm import Session

from app.agents import (
    cross_review_agent,
    final_answer_agent,
    reflection_agent,
    risk_agent,
)
from app.agents.schemas import CitationItem, FinalAnswerOutput
from app.core.config import get_settings
from app.models import (
    AIResponse,
    Claim,
    DeterministicCheck,
    Evidence,
    Question,
    Risk,
)
from app.services.demo import DemoJudge
from app.services.llm.base import LLMClient


def _claim_dict(claim: Claim) -> dict:
    return {
        "claim_id": str(claim.id),
        "display_id": claim.display_id,
        "claim_text": claim.claim_text,
        "importance": claim.importance,
        "verification_basis": claim.verification_basis,
        "source_models": claim.source_models,
        "verification_status": claim.verification_status,
    }


def cross_review(
    judge_client: LLMClient,
    question: Question,
    ai_responses: list[AIResponse],
    claims: list[Claim],
    fallback_notes: list[str],
) -> tuple[dict, str]:
    response_by_provider = {r.provider: r.response_text for r in ai_responses if r.status == "success"}
    claim_dicts = [_claim_dict(c) for c in claims]
    verification_dicts = [
        {
            "claim_id": str(c.id),
            "verification_status": c.verification_status,
            "verification_confidence": float(c.verification_confidence or 0),
        }
        for c in claims
    ]

    if len(response_by_provider) < 2:
        fallback_notes.append("교차 검토에 필요한 응답 부족")
        return {"cross_review_mode": "unavailable"}, "unavailable"
    parsed, meta = cross_review_agent.cross_review(
        judge_client,
        question.selected_question,
        response_by_provider.get("gpt"),
        response_by_provider.get("claude"),
        response_by_provider.get("gemini"),
        claim_dicts,
        verification_dicts,
    )
    if parsed is not None:
        review = parsed.model_dump()
        review["cross_review_mode"] = "llm_judge"
        return review, "llm_judge"

    fallback_notes.append(f"cross_review_failed:{meta.get('error')}")
    return {"cross_review_mode": "failed"}, "failed"


_RISK_PENALTY_BY_LEVEL = {"low": 0.0, "medium": 5.0, "high": 15.0}
_CONTRADICTION_PENALTY_BY_LEVEL = {"low": 3.0, "medium": 15.0, "high": 25.0}


def risk_analysis(
    db: Session,
    judge_client: LLMClient,
    question: Question,
    claims: list[Claim],
    evidences: list[Evidence],
    cross_review: dict,
    fallback_notes: list[str],
) -> list[Risk]:
    claim_dicts = [_claim_dict(c) for c in claims]
    verification_dicts = [
        {"claim_id": str(c.id), "verification_status": c.verification_status} for c in claims
    ]
    evidence_dicts = [
        {
            "evidence_id": str(e.id),
            "claim_id": str(e.claim_id),
            "source_type": e.source_type,
            "published_at": e.published_at.isoformat() if e.published_at else None,
            "relation": e.relation,
        }
        for e in evidences
    ]

    parsed, meta = (
        (None, {})
        if isinstance(judge_client, DemoJudge)
        else risk_agent.analyze_risks(
            judge_client, claim_dicts, verification_dicts, evidence_dicts, cross_review
        )
    )

    known_claim_ids = {str(c.id) for c in claims}
    risk_items: list[dict] = []
    if parsed is not None:
        for item in parsed.risks:
            risk_items.append(item.model_dump())
    else:
        if not isinstance(judge_client, DemoJudge):
            fallback_notes.append(f"risk_analysis_failed:{meta.get('error')}")
        contradicted = [c for c in claims if c.verification_status == "contradicted"]
        for c in contradicted:
            risk_items.append(
                {
                    "risk_type": "contradiction",
                    "risk_level": "high" if c.importance == "core" else "medium",
                    "description": f"{c.display_id}이(가) 채택된 근거와 모순됩니다. (rule_fallback)",
                    "affected_claim_ids": [str(c.id)],
                    "affects_core_answer": c.importance == "core",
                    "resolved_by_evidence": False,
                }
            )
        low_quality = [e for e in evidences if e.source_type in ("blog", "community")]
        if low_quality:
            risk_items.append(
                {
                    "risk_type": "source_credibility",
                    "risk_level": "low",
                    "description": "일부 근거가 블로그·커뮤니티 출처에 의존합니다. (rule_fallback)",
                    "affected_claim_ids": [],
                    "affects_core_answer": False,
                    "resolved_by_evidence": True,
                }
            )

    if question.question_type == "current_information" and not any(
        e.published_at and e.relation == "support" for e in evidences
    ):
        fallback_notes.append("지지 근거의 발행일을 확인할 수 없어 최신성 평가 불가")
    risk_items = [
        r
        for r in risk_items
        if r.get("risk_type") != "outdated_information" or any(e.published_at for e in evidences)
    ]

    rows: list[Risk] = []
    seen_keys: set[str] = set()
    for item in risk_items:
        affected_ids = [cid for cid in item.get("affected_claim_ids", []) if cid in known_claim_ids]
        primary_claim_id = affected_ids[0] if affected_ids else None
        risk_key = f"{item['risk_type']}:{primary_claim_id or 'global'}"
        if risk_key in seen_keys:
            continue
        seen_keys.add(risk_key)

        level = item.get("risk_level", "low")
        if item["risk_type"] == "contradiction":
            penalty = _CONTRADICTION_PENALTY_BY_LEVEL.get(level, 0.0)
            if item.get("affects_core_answer") and level == "high":
                penalty = 30.0
        else:
            penalty = _RISK_PENALTY_BY_LEVEL.get(level, 0.0)
        if item.get("resolved_by_evidence"):
            penalty = 0.0
        rows.append(
            Risk(
                question_id=question.id,
                claim_id=uuid.UUID(primary_claim_id) if primary_claim_id else None,
                risk_key=risk_key[:150],
                risk_type=item["risk_type"],
                risk_level=level,
                description=item.get("description", ""),
                affects_core_answer=bool(item.get("affects_core_answer", False)),
                resolved_by_evidence=bool(item.get("resolved_by_evidence", False)),
                penalty=penalty,
                detected_by="llm_judge" if parsed is not None else "rule_fallback",
            )
        )

    db.add_all(rows)
    db.flush()
    return rows


def final_answer_and_reflection(
    judge_client: LLMClient,
    question: Question,
    claims: list[Claim],
    deterministic_checks: list[DeterministicCheck],
    evidences: list[Evidence],
    cross_review: dict,
    risks: list[Risk],
    fallback_notes: list[str],
) -> tuple[FinalAnswerOutput, str, int]:
    claim_dicts = [_claim_dict(c) for c in claims]
    det_dicts = [
        {
            "claim_id": str(d.claim_id),
            "check_type": d.check_type,
            "check_passed": d.check_passed,
            "expected_result": d.expected_result,
        }
        for d in deterministic_checks
    ]
    verification_dicts = [
        {
            "claim_id": str(c.id),
            "verification_status": c.verification_status,
            "verification_reason": c.verification_reason,
        }
        for c in claims
    ]
    evidence_dicts = [
        {
            "evidence_id": str(e.id),
            "claim_id": str(e.claim_id),
            "title": e.title,
            "url": e.url,
            "relation": e.relation,
        }
        for e in evidences
    ]
    risk_dicts = [
        {"risk_type": r.risk_type, "risk_level": r.risk_level, "description": r.description} for r in risks
    ]
    known_evidence_by_id = {str(e.id): e for e in evidences}

    def _sanitize(output: FinalAnswerOutput) -> FinalAnswerOutput:
        clean_citations = []
        for c in output.citations:
            ev = known_evidence_by_id.get(c.evidence_id)
            if ev is None:
                continue
            clean_citations.append({"evidence_id": str(ev.id), "title": ev.title, "url": ev.url})
        output.citations = [CitationItem(**item) for item in clean_citations]
        return output

    if not any(c.verification_status == "verified" for c in claims):
        return assembled_fallback(claims, evidences), "assembled_fallback", 0
    parsed, meta = final_answer_agent.generate_final_answer(
        judge_client,
        question.original_question,
        question.refined_question,
        question.selected_question,
        question.answer_purpose,
        claim_dicts,
        det_dicts,
        verification_dicts,
        evidence_dicts,
        cross_review,
        risk_dicts,
    )
    attempts = 1

    if parsed is None:
        fallback_notes.append(f"final_answer_failed:{meta.get('error')}")
        return assembled_fallback(claims, evidences), "assembled_fallback", attempts

    parsed = _sanitize(parsed)

    if not get_settings().pipeline_fast_mode:
        reflection_parsed, reflection_meta = reflection_agent.reflect(
            judge_client, question.selected_question, parsed, claim_dicts, verification_dicts, evidence_dicts
        )
        attempts += 1
        if (
            reflection_parsed is not None
            and not reflection_parsed.passed
            and reflection_parsed.revised is not None
        ):
            parsed = _sanitize(reflection_parsed.revised)
        elif reflection_parsed is not None and not reflection_parsed.passed:
            fallback_notes.append("최종 검토에서 문제 발견")
            return assembled_fallback(claims, evidences), "assembled_fallback", attempts
        elif reflection_parsed is None:
            fallback_notes.append(f"reflection_failed:{reflection_meta.get('error')}")

    return parsed, "llm_judge", attempts


def assembled_fallback(claims: list[Claim], evidences: list[Evidence]) -> FinalAnswerOutput:
    verified_core = [c for c in claims if c.importance == "core" and c.verification_status == "verified"]
    weak_or_worse = [
        c for c in claims if c.verification_status in ("weak_evidence", "unsupported", "contradicted")
    ]

    if verified_core:
        body = " ".join(c.claim_text for c in verified_core)
    else:
        body = "핵심 주장에 대한 충분한 근거를 확보하지 못했습니다."

    cautions = [f"{c.display_id}은(는) 근거가 제한적이므로 참고용으로만 사용하세요." for c in weak_or_worse]
    citations = [
        {"evidence_id": str(e.id), "title": e.title, "url": e.url}
        for e in evidences
        if e.relation == "support" and e.claim_id in {c.id for c in verified_core}
    ]
    return FinalAnswerOutput(
        summary=body[:300],
        final_answer=body,
        cautions=cautions,
        citations=[
            {"evidence_id": c["evidence_id"], "title": c["title"], "url": c["url"]} for c in citations
        ],
    )
