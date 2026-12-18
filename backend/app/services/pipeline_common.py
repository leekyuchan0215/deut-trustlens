"""Persist progress and group evidence by claim."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Question

STAGE_LABELS = {
    "question_analysis": "질문 분석",
    "ai_generation": "AI 답변 생성",
    "claim_extraction": "Claim 추출",
    "claim_consolidation": "Claim 통합",
    "verification_strategy": "검증 방식 분류",
    "deterministic_verification": "결정적 검증",
    "search_query_generation": "검색어 생성",
    "evidence_search": "외부 근거 검색",
    "chunking": "문서 분할",
    "embedding": "임베딩 생성",
    "evidence_selection": "근거 선정",
    "claim_verification": "Claim 검증",
    "cross_review": "교차 검토",
    "risk_analysis": "위험 분석",
    "final_answer": "최종 답변 생성",
    "result_storage": "결과 저장",
    "completed": "완료",
}


def advance_stage(
    db: Session, question: Question, stage: str, display_stage: str, percent: int, duration_ms: int
) -> None:
    question.current_stage = stage
    question.display_stage = display_stage
    question.progress_percent = percent
    question.estimated_remaining_seconds = None
    question.stage_details = [
        *question.stage_details,
        {
            "stage": stage,
            "display_stage": display_stage,
            "label": STAGE_LABELS.get(stage, stage),
            "status": "completed",
            "duration_ms": duration_ms,
        },
    ]
    question.updated_at = datetime.now(UTC)
    db.add(question)
    # Keep the result and completed status in the same transaction.
    if stage != "result_storage":
        db.commit()


def build_claim_evidence_relations(claims: list, evidences: list) -> list[dict]:
    """Group evidences by claim into the shape app/schemas/common.py::
    ClaimEvidenceRelationObject and frontend lib/types.ts::ClaimEvidenceRelation
    expect: one entry per claim with a nested evidences[] list, not one flat
    entry per (claim, evidence) pair."""
    evidences_by_claim: dict = {}
    for e in evidences:
        evidences_by_claim.setdefault(e.claim_id, []).append(
            {"evidence_id": str(e.id), "title": e.title, "domain": e.domain}
        )
    return [
        {
            "claim_id": str(c.id),
            "claim_text": c.claim_text,
            "verification_status": c.verification_status,
            "evidences": evidences_by_claim.get(c.id, []),
        }
        for c in claims
    ]


def mark_failed(db: Session, question_id: str, error_code: str, error_message: str) -> None:
    question = db.get(Question, UUID(question_id))
    if question is None or question.status not in ("queued", "processing"):
        return
    question.status = "failed"
    question.completed_at = datetime.now(UTC)
    question.estimated_remaining_seconds = None
    question.error_code = error_code
    question.error_message = error_message
    question.updated_at = datetime.now(UTC)
    db.add(question)
    db.commit()


MAX_PARALLEL_CLAIM_WORKERS = 5


def parallel_for_each(items: list, fn) -> None:
    """Run fn(item) for each item concurrently (pure-LLM calls only — no
    shared DB session may be touched inside fn)."""
    if not items:
        return
    settings = get_settings()
    workers = 8 if settings.pipeline_fast_mode else MAX_PARALLEL_CLAIM_WORKERS
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        list(pool.map(fn, items))
