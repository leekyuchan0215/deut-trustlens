"""Claim strategy, deterministic checks and evidence retrieval."""

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.agents import (
    verification_agent,
)
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import (
    Claim,
    DeterministicCheck,
    DocumentChunk,
    DocumentEmbedding,
    Evidence,
    Question,
    SearchDocument,
)
from app.services import deterministic_verification as detcheck
from app.services import hybrid_search, tavily_service
from app.services.chunking import chunk_text
from app.services.demo import DemoJudge
from app.services.embedding_service import EmbeddingService
from app.services.llm.base import LLMClient, ProviderError
from app.services.pipeline_common import parallel_for_each
from app.utils.source_quality import quality_for_source_type

logger = logging.getLogger(__name__)


class ClaimContext:
    def __init__(self, claim: Claim):
        self.claim = claim
        self.requires_web_search = False
        self.requires_deterministic_check = False
        self.keyword_queries: list[str] = []
        self.semantic_queries: list[str] = []
        self.recency_required = False
        self.evidences: list[Evidence] = []
        self.cited_support: set[uuid.UUID] = set()
        self.verification_mode: str = "pending"


def web_search_contexts(claim_ctx_by_id: dict[uuid.UUID, ClaimContext]) -> list[ClaimContext]:
    """Claims that still need Tavily + hybrid retrieval."""
    settings = get_settings()
    ctxs = [
        ctx
        for ctx in claim_ctx_by_id.values()
        if ctx.verification_mode != "resolved"
        and (
            getattr(ctx, "requires_web_search", False)
            or ctx.claim.verification_basis in ("authoritative_fact", "web_evidence", "mixed")
        )
    ]
    if not settings.pipeline_fast_mode:
        return ctxs
    core_ctxs = [ctx for ctx in ctxs if ctx.claim.importance == "core"]
    other_ctxs = [ctx for ctx in ctxs if ctx.claim.importance != "core"]
    selected = (core_ctxs + other_ctxs)[: settings.fast_mode_max_web_claims]
    selected_ids = {ctx.claim.id for ctx in selected}
    for ctx in claim_ctx_by_id.values():
        if ctx.claim.id not in selected_ids:
            ctx.requires_web_search = False
    return selected


def verification_strategy(judge_client: LLMClient, claim_ctx_by_id: dict, fallback_notes: list[str]) -> None:
    def _classify(ctx: ClaimContext) -> None:
        if isinstance(judge_client, DemoJudge):
            ctx.requires_web_search = not judge_client.math
            ctx.requires_deterministic_check = judge_client.math
            return
        parsed, _meta = verification_agent.classify_verification_basis(judge_client, ctx.claim.claim_text)
        if parsed is not None:
            ctx.claim.verification_basis = parsed.verification_basis
            ctx.requires_web_search = parsed.requires_web_search
            ctx.requires_deterministic_check = parsed.requires_deterministic_check
        else:
            fallback_notes.append(f"verification_strategy_failed:{ctx.claim.display_id}")
            ctx.requires_deterministic_check = ctx.claim.verification_basis == "deterministic"
            ctx.requires_web_search = ctx.claim.verification_basis in (
                "authoritative_fact",
                "web_evidence",
                "mixed",
            )

    parallel_for_each(list(claim_ctx_by_id.values()), _classify)


def deterministic_verification(
    db: Session, judge_client: LLMClient, claim_ctx_by_id: dict, fallback_notes: list[str]
) -> list[DeterministicCheck]:
    target_ctxs = [
        ctx
        for ctx in claim_ctx_by_id.values()
        if ctx.claim.verification_basis == "deterministic"
        or (ctx.requires_deterministic_check and not ctx.requires_web_search)
    ]
    extraction_by_claim_id: dict = {}

    def _extract(ctx: ClaimContext) -> None:
        parsed, _meta = (
            (judge_client.calculation(ctx.claim.claim_text), {})
            if isinstance(judge_client, DemoJudge)
            else verification_agent.extract_deterministic(judge_client, ctx.claim.claim_text)
        )
        extraction_by_claim_id[ctx.claim.id] = parsed

    parallel_for_each(target_ctxs, _extract)

    rows: list[DeterministicCheck] = []
    for ctx in target_ctxs:
        parsed = extraction_by_claim_id.get(ctx.claim.id)
        if parsed is None or not parsed.ai_claimed_result:
            fallback_notes.append(f"deterministic_extraction_failed:{ctx.claim.display_id}")
            ctx.claim.verification_status = "weak_evidence"
            ctx.claim.verification_confidence = None
            ctx.claim.verification_reason = "결정적 검증 입력을 추출하지 못했습니다."
            ctx.claim.verification_mode = "failed"
            ctx.claim.limitations = ["결정적 검증 입력 추출 실패"]
            ctx.verification_mode = "resolved"
            continue

        result = detcheck.run_check(
            check_type=parsed.check_type,
            input_expression=parsed.input_expression,
            ai_claimed_result=parsed.ai_claimed_result,
            variables=parsed.variables,
            from_unit=parsed.from_unit,
            to_unit=parsed.to_unit,
            value=parsed.value,
            from_base=parsed.from_base,
            to_base=parsed.to_base,
        )
        ctx.verification_mode = "resolved"

        check_row = DeterministicCheck(
            question_id=ctx.claim.question_id,
            claim_id=ctx.claim.id,
            check_type=result.check_type,
            input_expression=result.input_expression,
            expected_result=result.expected_result,
            ai_claimed_result=result.ai_claimed_result,
            check_passed=result.check_passed,
            verification_status=result.verification_status,
            verification_confidence=result.verification_confidence,
            verification_reason=result.verification_reason,
            execution_detail=result.execution_detail,
            limitations=result.limitations,
        )
        rows.append(check_row)

        ctx.claim.verification_status = result.verification_status
        ctx.claim.verification_confidence = result.verification_confidence
        ctx.claim.verification_reason = result.verification_reason
        ctx.claim.verification_mode = "deterministic"
        ctx.claim.direct_evidence_strength = 100.0 if result.check_passed else 0.0
        ctx.claim.cross_source_agreement = 100.0 if result.check_passed else 0.0
        ctx.claim.positive_factors = ["독립 계산/변환 결과와 AI 응답이 일치함"] if result.check_passed else []
        ctx.claim.deductions = [] if result.check_passed else ["독립 계산/변환 결과와 AI 응답이 불일치함"]
        if result.verification_status == "weak_evidence":
            ctx.claim.verification_mode = "failed"
            ctx.claim.verification_confidence = None
            ctx.claim.deductions = ["독립 검증을 완료하지 못했습니다."]
        ctx.claim.limitations = result.limitations

    db.add_all(rows)
    db.flush()

    evidence_rows = []
    for ctx in claim_ctx_by_id.values():
        check_row = next((r for r in rows if r.claim_id == ctx.claim.id), None)
        if check_row is None or check_row.verification_status not in ("verified", "contradicted"):
            continue
        evidence_rows.append(
            Evidence(
                question_id=ctx.claim.question_id,
                claim_id=ctx.claim.id,
                deterministic_check_id=check_row.id,
                title="결정적 계산/변환 검증",
                url=None,
                domain=None,
                snippet=check_row.verification_reason,
                source_name="Deterministic Verifier",
                source_type="deterministic_verifier",
                relation="support" if check_row.check_passed else "contradict",
                source_quality_score=100.0,
                directness_score=100.0,
                support_score=100.0 if check_row.check_passed else 0.0,
                rank=1,
                selection_reason=check_row.verification_reason,
            )
        )
    db.add_all(evidence_rows)
    for ctx in claim_ctx_by_id.values():
        ctx.evidences.extend(e for e in evidence_rows if e.claim_id == ctx.claim.id)
    db.flush()
    return rows


def search_query_generation(
    judge_client: LLMClient, claim_ctx_by_id: dict, question: Question, fallback_notes: list[str]
) -> None:
    target_ctxs = web_search_contexts(claim_ctx_by_id)
    fast_mode = get_settings().pipeline_fast_mode

    def _generate(ctx: ClaimContext) -> None:
        parsed, _meta = verification_agent.generate_search_queries(
            judge_client, ctx.claim.claim_text, ctx.claim.verification_basis
        )
        if parsed is not None and (parsed.keyword_queries or parsed.semantic_queries):
            ctx.keyword_queries = parsed.keyword_queries or [ctx.claim.normalized_claim[:80]]
            ctx.semantic_queries = parsed.semantic_queries or [ctx.claim.normalized_claim]
            ctx.recency_required = parsed.recency_required
        else:
            fallback_notes.append(f"search_query_generation_failed:{ctx.claim.display_id}")
            ctx.keyword_queries = [ctx.claim.normalized_claim[:80]]
            ctx.semantic_queries = [ctx.claim.normalized_claim]
            ctx.recency_required = question.question_type == "current_information"
        if fast_mode:
            ctx.keyword_queries = ctx.keyword_queries[:1]
            ctx.semantic_queries = ctx.semantic_queries[:1]
        ctx.requires_web_search = True

    parallel_for_each(target_ctxs, _generate)


def evidence_search(
    db: Session, question: Question, claim_ctx_by_id: dict, fallback_notes: list[str]
) -> list[SearchDocument]:
    all_queries: set[str] = set()
    any_recency = False
    for ctx in web_search_contexts(claim_ctx_by_id):
        all_queries.update(getattr(ctx, "keyword_queries", []))
        all_queries.update(getattr(ctx, "semantic_queries", []))
        any_recency = any_recency or getattr(ctx, "recency_required", False)

    if not all_queries:
        return []

    try:
        results = (
            DemoJudge(question.selected_question).search()
            if question.execution_mode == "mock"
            else tavily_service.search_many(sorted(all_queries), recency_required=any_recency)
        )
    except ProviderError as exc:
        fallback_notes.append(f"tavily_search_failed:{exc.message}")
        logger.warning("tavily_search_unavailable error=%s", exc)
        return []

    rows = []
    seen = set()
    for result in results:
        if result.url in seen or result.content_hash in seen:
            continue
        seen.update([result.url, result.content_hash])
        rows.append(
            SearchDocument(
                question_id=question.id,
                title=result.title,
                url=result.url,
                domain=result.domain,
                content=result.content,
                summary=result.content[:300] if result.content else None,
                source_name=result.domain,
                source_type=result.source_type,
                published_at=result.published_at,
                searched_at=datetime.now(UTC),
                search_query=result.search_query[:2000],
                content_hash=result.content_hash,
            )
        )
    db.add_all(rows)
    db.flush()
    return rows


def chunking(db: Session, documents: list[SearchDocument]) -> None:
    for document in documents:
        seen_hashes = set()
        for chunk in chunk_text(document.content or "", get_settings().chunk_max_chars):
            if chunk.chunk_hash in seen_hashes:
                continue
            seen_hashes.add(chunk.chunk_hash)
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    token_count=chunk.token_count,
                    chunk_hash=chunk.chunk_hash,
                )
            )
    db.flush()


def embedding(db: Session, documents: list[SearchDocument], fallback_notes: list[str]) -> None:
    if not documents:
        return
    document_ids = [d.id for d in documents]
    chunks = db.query(DocumentChunk).filter(DocumentChunk.document_id.in_(document_ids)).all()
    if not chunks:
        return
    try:
        service = EmbeddingService()
        texts = list(dict.fromkeys(c.content for c in chunks))
        by_text = dict(zip(texts, service.embed(texts), strict=True))
        vectors = [by_text[c.content] for c in chunks]
    except (ProviderError, ValueError) as exc:
        fallback_notes.append("embedding_failed")
        logger.warning("embedding_unavailable type=%s", type(exc).__name__)
        return

    rows = []
    for chunk, vector in zip(chunks, vectors, strict=False):
        rows.append(
            DocumentEmbedding(
                chunk_id=chunk.id,
                embedding_provider="openai",
                embedding_model=service.model_name,
                dimension=len(vector),
                embedding=vector,
                is_mock=False,
            )
        )
    db.add_all(rows)
    db.flush()


def evidence_selection(
    db: Session, judge_client: LLMClient, claim_ctx_by_id: dict, question: Question, fallback_notes: list[str]
) -> list[Evidence]:
    embedding_service = None
    try:
        if question.execution_mode == "real":
            embedding_service = EmbeddingService()
    except ProviderError:
        pass

    target_ctxs = [
        ctx for ctx in web_search_contexts(claim_ctx_by_id) if getattr(ctx, "requires_web_search", False)
    ]
    fast_mode = get_settings().pipeline_fast_mode
    hybrid_top_k = get_settings().fast_mode_hybrid_top_k if fast_mode else 5

    # Phase 1 (parallel): each worker opens its own short-lived read session
    # for hybrid_search — the shared `db` session is never touched off-thread.
    prepared: dict = {}

    semantic_queries = sorted({q for ctx in target_ctxs for q in ctx.semantic_queries})
    vectors = {}
    if (
        embedding_service
        and semantic_queries
        and not any(n.startswith(("embedding_failed", "tavily_search_failed")) for n in fallback_notes)
    ):
        try:
            vectors = dict(zip(semantic_queries, embedding_service.embed(semantic_queries), strict=True))
        except (ProviderError, ValueError):
            fallback_notes.append("query_embedding_failed")

    def _prepare(ctx: ClaimContext) -> None:
        query_embeddings = [vectors[q] for q in ctx.semantic_queries if q in vectors]
        local_db = SessionLocal()
        try:
            candidates = hybrid_search.search(
                local_db,
                question.id,
                getattr(ctx, "keyword_queries", []),
                query_embeddings,
                top_k=hybrid_top_k,
            )
            resolved = [
                {
                    "document_id": c.document.id,
                    "chunk_id": c.chunk.id,
                    "title": c.document.title,
                    "url": c.document.url,
                    "domain": c.document.domain,
                    "snippet": (c.chunk.content or "")[:500],
                    "source_type": c.document.source_type,
                    "published_at": c.document.published_at,
                    "searched_at": c.document.searched_at,
                    "keyword_score": c.keyword_score,
                    "vector_score": c.vector_score,
                    "hybrid_score": c.hybrid_score,
                }
                for c in candidates
            ]
        finally:
            local_db.close()

        if not resolved:
            prepared[ctx.claim.id] = None
            return

        candidate_dicts = [
            {
                "evidence_id": str(r["chunk_id"]),
                "title": r["title"],
                "url": r["url"],
                "domain": r["domain"],
                "snippet": r["snippet"][:300],
                "source_type": r["source_type"],
                "keyword_score": r["keyword_score"],
                "vector_score": r["vector_score"],
                "hybrid_score": r["hybrid_score"],
            }
            for r in resolved
        ]
        parsed, _meta = (
            (judge_client.evaluate(candidate_dicts), {})
            if isinstance(judge_client, DemoJudge)
            else verification_agent.evaluate_evidence(judge_client, ctx.claim.claim_text, candidate_dicts)
        )
        prepared[ctx.claim.id] = (resolved, parsed)

    parallel_for_each(target_ctxs, _prepare)

    # Phase 2 (sequential, main thread): build ORM rows on the shared session.
    all_evidences = [e for ctx in claim_ctx_by_id.values() for e in ctx.evidences]
    for ctx in target_ctxs:
        outcome = prepared.get(ctx.claim.id)
        if outcome is None:
            continue
        resolved, parsed = outcome
        resolved_by_chunk_id = {str(r["chunk_id"]): r for r in resolved}

        rows: list[Evidence] = []
        if parsed is not None and parsed.selected_evidences:
            for rank, sel in enumerate(parsed.selected_evidences, start=1):
                r = resolved_by_chunk_id.pop(sel.evidence_id, None)
                if r is None:
                    continue  # never persist an evidence_id the candidate list didn't offer
                rows.append(
                    Evidence(
                        question_id=question.id,
                        claim_id=ctx.claim.id,
                        document_id=r["document_id"],
                        chunk_id=r["chunk_id"],
                        title=r["title"],
                        url=r["url"],
                        domain=r["domain"],
                        snippet=r["snippet"],
                        source_name=r["domain"],
                        source_type=r["source_type"],
                        published_at=r["published_at"],
                        searched_at=r["searched_at"],
                        relation=sel.relation,
                        keyword_score=r["keyword_score"],
                        vector_score=r["vector_score"],
                        hybrid_score=r["hybrid_score"],
                        source_quality_score=quality_for_source_type(r["source_type"]),
                        directness_score=sel.directness_score,
                        support_score=sel.support_score,
                        rank=rank,
                        selection_reason=sel.selection_reason,
                    )
                )
        elif parsed is None:
            ctx.claim.verification_mode = "failed"
            fallback_notes.append(f"evidence_evaluation_failed:{ctx.claim.display_id}")
        db.add_all(rows)
        ctx.evidences.extend(rows)
        all_evidences.extend(rows)

    db.flush()
    return all_evidences


def claim_verification(judge_client: LLMClient, claim_ctx_by_id: dict, fallback_notes: list[str]) -> None:
    target_ctxs = [ctx for ctx in claim_ctx_by_id.values() if ctx.verification_mode != "resolved"]

    def _verify(ctx: ClaimContext) -> None:
        evidence_dicts = [
            {
                "evidence_id": str(e.id),
                "snippet": e.snippet,
                "published_at": e.published_at.isoformat() if e.published_at else None,
                "title": e.title,
                "source_type": e.source_type,
                "relation": e.relation,
                "source_quality_score": float(e.source_quality_score),
                "directness_score": float(e.directness_score),
                "support_score": float(e.support_score),
            }
            for e in ctx.evidences
        ]

        if not evidence_dicts:
            if any(n.startswith("tavily_search_failed") for n in fallback_notes):
                ctx.claim.verification_mode = "failed"
            ctx.claim.verification_status = "unsupported"
            ctx.claim.verification_mode = ctx.claim.verification_mode or "no_evidence"
            ctx.claim.verification_reason = (
                "근거 평가 실패" if ctx.claim.verification_mode == "failed" else "채택할 근거가 없습니다."
            )
            return
        parsed, _meta = (
            (judge_client.verify(evidence_dicts), {})
            if isinstance(judge_client, DemoJudge)
            else verification_agent.verify_claim(
                judge_client, ctx.claim.claim_text, ctx.claim.verification_basis, None, evidence_dicts
            )
        )
        relations = {
            e["relation"] for e in evidence_dicts if parsed and e["evidence_id"] in parsed.evidence_ids
        }
        required = {"verified": "support", "contradicted": "contradict"}
        if parsed and (
            parsed.verification_status not in required or required[parsed.verification_status] in relations
        ):
            if parsed.verification_status == "verified":
                for evidence in ctx.evidences:
                    if str(evidence.id) in parsed.evidence_ids and evidence.relation == "support":
                        ctx.cited_support.add(evidence.id)
            ctx.claim.verification_status = parsed.verification_status
            ctx.claim.verification_confidence = parsed.verification_confidence
            ctx.claim.verification_reason = parsed.verification_reason
            ctx.claim.verification_mode = "demo" if isinstance(judge_client, DemoJudge) else "llm_judge"
            ctx.claim.direct_evidence_strength = parsed.direct_evidence_strength
            ctx.claim.cross_source_agreement = parsed.cross_source_agreement
            ctx.claim.positive_factors = parsed.positive_factors
            ctx.claim.deductions = parsed.deductions
            ctx.claim.limitations = parsed.limitations
            return

        fallback_notes.append(f"claim_verification_failed:{ctx.claim.display_id}")
        ctx.claim.verification_status = "unsupported"
        ctx.claim.verification_mode = "failed"
        ctx.claim.verification_reason = "Judge 검증 실패 또는 근거 ID 불일치"
        ctx.claim.verification_confidence = None

    parallel_for_each(target_ctxs, _verify)
