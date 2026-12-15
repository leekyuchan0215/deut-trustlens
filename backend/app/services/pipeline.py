"""Shared analysis pipeline for local samples and external providers."""

import logging
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.agents import (
    answer_agent,
    claim_agent,
)
from app.agents.question_agent import analyze_question
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import (
    AIResponse,
    Claim,
    DeterministicCheck,
    Evidence,
    Question,
    Risk,
    SearchDocument,
)
from app.services import review, verification
from app.services.demo import PROVIDERS, DemoJudge
from app.services.llm.base import LLMClient, ProviderError
from app.services.llm.router import get_judge_client
from app.services.pipeline_common import advance_stage as _advance
from app.services.pipeline_common import mark_failed as _mark_failed
from app.services.pipeline_common import parallel_for_each
from app.services.result_storage import save_result
from app.utils.enums import PIPELINE_STEPS

logger = logging.getLogger("trustlens.pipeline")


def _trim_claims_for_fast_mode(claims: list[Claim]) -> list[Claim]:
    settings = get_settings()
    if not settings.pipeline_fast_mode or len(claims) <= settings.fast_mode_max_claims:
        return claims
    core = [c for c in claims if c.importance == "core"]
    supporting = [c for c in claims if c.importance != "core"]
    return (core + supporting)[: settings.fast_mode_max_claims]


def run_pipeline(question_id: str) -> None:
    db = SessionLocal()
    try:
        _run(db, question_id)
    except Exception as exc:  # noqa: BLE001 - isolate background jobs
        logger.error(
            "pipeline failed question_id=%s type=%s line=%s",
            question_id,
            type(exc).__name__,
            exc.__traceback__.tb_next.tb_lineno if exc.__traceback__.tb_next else 0,
        )
        db.rollback()
        _mark_failed(db, question_id, "PIPELINE_ERROR", "분석 처리 중 예상치 못한 오류가 발생했습니다.")
    finally:
        db.close()


def _run(db: Session, question_id: str) -> None:
    question = db.get(Question, uuid.UUID(question_id))
    if question is None or question.status != "queued":
        return

    try:
        judge_client, _resolution = (
            (DemoJudge(question.selected_question), "demo")
            if question.execution_mode == "mock"
            else get_judge_client()
        )
    except ProviderError as exc:
        _mark_failed(
            db,
            question_id,
            "NO_JUDGE_PROVIDER_AVAILABLE",
            f"사용 가능한 AI Provider가 없습니다: {exc.message}",
        )
        return

    question.status = "processing"
    question.started_at = datetime.now(UTC)
    db.add(question)
    db.commit()

    fallback_notes: list[str] = []
    judge_attempts = 0

    ai_responses: list[AIResponse] = []
    claims: list[Claim] = []
    claim_ctx_by_id: dict[uuid.UUID, verification.ClaimContext] = {}
    deterministic_checks: list[DeterministicCheck] = []
    documents: list[SearchDocument] = []
    all_evidences: list[Evidence] = []
    risks: list[Risk] = []
    cross_review: dict = {}
    cross_review_mode = "llm_judge"

    for stage, display_stage, percent in PIPELINE_STEPS:
        if stage != "completed":
            question.current_stage = stage
            question.display_stage = display_stage
            db.commit()
        started = time.monotonic()

        if stage == "question_analysis" and question.execution_mode == "real":
            analysis, mode = analyze_question(question.selected_question, question.answer_purpose)
            if mode != "llm_judge":
                fallback_notes.append("질문 분석에 규칙 기반 분류 사용")
            question.question_type = analysis.question_type
            question.verification_basis = analysis.verification_basis
            question.suggested_keywords = analysis.suggested_keywords
            question.tags = analysis.suggested_keywords[:2]
        elif stage == "ai_generation":
            if isinstance(judge_client, DemoJudge):
                ai_responses = [
                    AIResponse(
                        question_id=question.id,
                        provider=p,
                        model_name="demo-" + p,
                        status="success",
                        response_text=judge_client.response(p),
                    )
                    for p in PROVIDERS
                ]
                db.add_all(ai_responses)
            else:
                ai_responses = _run_ai_generation(db, question)
            if any(r.status != "success" for r in ai_responses):
                fallback_notes.append("일부 AI 응답 실패")
            if not any(r.status == "success" for r in ai_responses):
                _mark_failed(
                    db,
                    question_id,
                    "ALL_PROVIDERS_FAILED",
                    "GPT, Claude, Gemini 모두 응답에 실패하여 분석을 진행할 수 없습니다.",
                )
                return

        elif stage == "claim_extraction":
            claims_by_provider = _run_claim_extraction(judge_client, question, ai_responses, fallback_notes)

        elif stage == "claim_consolidation":
            claims = _run_claim_consolidation(db, judge_client, question, claims_by_provider, fallback_notes)

            claim_ctx_by_id = {c.id: verification.ClaimContext(c) for c in claims}
            if not claims:
                _mark_failed(
                    db,
                    question_id,
                    "NO_CLAIMS_EXTRACTED",
                    "AI 답변에서 검증 가능한 Claim을 추출하지 못했습니다.",
                )
                return

        elif stage == "verification_strategy":
            verification.verification_strategy(judge_client, claim_ctx_by_id, fallback_notes)

        elif stage == "deterministic_verification":
            deterministic_checks = verification.deterministic_verification(
                db, judge_client, claim_ctx_by_id, fallback_notes
            )

        elif stage == "search_query_generation":
            if isinstance(judge_client, DemoJudge):
                for ctx in verification.web_search_contexts(claim_ctx_by_id):
                    ctx.keyword_queries = [judge_client.expression]
                    ctx.semantic_queries = [judge_client.query]
            else:
                verification.search_query_generation(judge_client, claim_ctx_by_id, question, fallback_notes)

        elif stage == "evidence_search":
            documents = verification.evidence_search(db, question, claim_ctx_by_id, fallback_notes)

        elif stage == "chunking":
            verification.chunking(db, documents)

        elif stage == "embedding":
            verification.embedding(db, documents, fallback_notes, demo=question.execution_mode == "mock")

        elif stage == "evidence_selection":
            all_evidences = verification.evidence_selection(
                db, judge_client, claim_ctx_by_id, question, fallback_notes
            )

        elif stage == "claim_verification":
            verification.claim_verification(judge_client, claim_ctx_by_id, fallback_notes)

        elif stage == "cross_review":
            if isinstance(judge_client, DemoJudge):
                cross_review_mode = "demo"
                cross_review = {
                    "consensus": [c.claim_text for c in claims if len(c.source_models) > 1],
                    "contradictions": [
                        c.claim_text for c in claims if c.verification_status == "contradicted"
                    ],
                    "cross_review_mode": "demo",
                }
            else:
                cross_review, cross_review_mode = review.cross_review(
                    judge_client, question, ai_responses, claims, fallback_notes
                )

        elif stage == "risk_analysis":
            risks = review.risk_analysis(
                db, judge_client, question, claims, all_evidences, cross_review, fallback_notes
            )

        elif stage == "final_answer":
            if isinstance(judge_client, DemoJudge):
                final_answer_output, final_answer_mode, judge_attempts = (
                    review.assembled_fallback(claims, all_evidences),
                    "demo",
                    0,
                )
                final_answer_output.cautions.append("데모 · 답변과 의미 판정은 모의 데이터입니다.")
            else:
                final_answer_output, final_answer_mode, judge_attempts = review.final_answer_and_reflection(
                    judge_client,
                    question,
                    claims,
                    deterministic_checks,
                    all_evidences,
                    cross_review,
                    risks,
                    fallback_notes,
                )

        elif stage == "result_storage":
            save_result(
                db,
                question,
                judge_client,
                ai_responses,
                claims,
                deterministic_checks,
                documents,
                all_evidences,
                risks,
                cross_review,
                cross_review_mode,
                final_answer_output,
                final_answer_mode,
                judge_attempts,
                fallback_notes,
                {eid for ctx in claim_ctx_by_id.values() for eid in ctx.cited_support},
            )

        if stage == "completed":
            question.status = "completed"
            question.completed_at = datetime.now(UTC)
        duration_ms = round((time.monotonic() - started) * 1000)
        _advance(db, question, stage, display_stage, percent, duration_ms)


def _run_ai_generation(db: Session, question: Question) -> list[AIResponse]:
    results = answer_agent.generate_answers(
        question.selected_question,
        question.question_type or "general",
        question.verification_basis or "mixed",
        question.answer_purpose,
    )
    rows = []
    for r in results:
        row = AIResponse(
            question_id=question.id,
            provider=r.provider,
            model_name=r.model_name,
            status=r.status,
            response_text=r.response_text,
            latency_ms=r.latency_ms,
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
            total_tokens=r.total_tokens,
            estimated_cost=r.estimated_cost,
            error_code=r.error_code,
            error_message=r.error_message,
        )
        rows.append(row)
        if r.status != "success":
            logger.warning("provider_failed provider=%s error=%s", r.provider, r.error_message)
    db.add_all(rows)
    db.flush()
    return rows


def _run_claim_extraction(
    judge_client: LLMClient, question: Question, ai_responses: list[AIResponse], fallback_notes: list[str]
) -> dict[str, list]:
    claims_by_provider: dict[str, list] = {}
    successful = [r for r in ai_responses if r.status == "success" and r.response_text]

    def _extract(response: AIResponse) -> None:
        if isinstance(judge_client, DemoJudge):
            claims_by_provider[response.provider] = [judge_client.extract(response.response_text)]
            return
        parsed, meta = claim_agent.extract_claims(
            judge_client, question.selected_question, response.provider, response.response_text
        )
        if parsed is None:
            fallback_notes.append(f"claim_extraction_failed:{response.provider}:{meta.get('error')}")
            claims_by_provider[response.provider] = []
            return
        claims_by_provider[response.provider] = parsed.claims

    parallel_for_each(successful, _extract)
    return claims_by_provider


def _run_claim_consolidation(
    db: Session,
    judge_client: LLMClient,
    question: Question,
    claims_by_provider: dict[str, list],
    fallback_notes: list[str],
) -> list[Claim]:
    parsed, _meta = (
        (None, {})
        if isinstance(judge_client, DemoJudge)
        else claim_agent.consolidate_claims(judge_client, claims_by_provider)
    )
    rows: list[Claim] = []

    if parsed is not None and parsed.claims:
        for idx, item in enumerate(parsed.claims, start=1):
            rows.append(
                Claim(
                    question_id=question.id,
                    display_id=f"C{idx}",
                    claim_text=item.claim_text,
                    normalized_claim=item.normalized_claim,
                    claim_type=item.claim_type,
                    importance=item.importance,
                    verification_basis=item.verification_basis,
                    source_models=item.source_models or [],
                    verification_status="pending",
                )
            )
    else:
        if not isinstance(judge_client, DemoJudge):
            fallback_notes.append("claim_consolidation_failed")
        idx = 0
        for provider, extracted in sorted(claims_by_provider.items()):
            for item in extracted:
                idx += 1
                rows.append(
                    Claim(
                        question_id=question.id,
                        display_id=f"C{idx}",
                        claim_text=item.claim_text,
                        normalized_claim=item.normalized_claim,
                        claim_type=item.claim_type,
                        importance=item.importance,
                        verification_basis=item.verification_basis,
                        source_models=[provider],
                        verification_status="pending",
                    )
                )
    unique = {}
    valid = {name for name, items in claims_by_provider.items() if items}
    for row in rows:
        key = " ".join((row.normalized_claim or row.claim_text).casefold().split())
        if not key:
            continue
        existing = unique.setdefault(key, row)
        existing.source_models = sorted((set(existing.source_models) | set(row.source_models)) & valid)
        if row.importance == "core":
            existing.importance = "core"
    rows = _trim_claims_for_fast_mode([c for c in unique.values() if c.source_models][:12])
    for i, row in enumerate(rows, 1):
        row.display_id = f"C{i}"
        if len(valid) > 1:
            row.consensus_score = round(100 * len(row.source_models) / len(valid), 2)
            row.consensus_level = (
                "high" if row.consensus_score >= 85 else ("medium" if row.consensus_score >= 60 else "low")
            )
    db.add_all(rows)
    db.flush()
    return rows
