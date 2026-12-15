from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import AIResponse, FinalResult, Question, TrustScore
from app.schemas.history import HistoryItem, HistoryResponse

_SORT_MAP = {
    "newest": (Question.created_at, "desc"),
    "oldest": (Question.created_at, "asc"),
    "score_high": (TrustScore.total_score, "desc"),
    "score_low": (TrustScore.total_score, "asc"),
}


def get_history(
    db: Session,
    search: str | None,
    status: str | None,
    min_score: float | None,
    max_score: float | None,
    provider: str | None,
    sort: str,
    limit: int,
    offset: int,
) -> HistoryResponse:
    query = (
        select(Question, TrustScore, FinalResult)
        .outerjoin(FinalResult, FinalResult.question_id == Question.id)
        .outerjoin(TrustScore, TrustScore.question_id == Question.id)
    )

    if search:
        like = f"%{search}%"
        query = query.where(
            or_(Question.selected_question.ilike(like), Question.original_question.ilike(like))
        )
    if status:
        query = query.where(Question.status == status)
    if min_score is not None or max_score is not None:
        query = query.where(TrustScore.grade != "평가 불가")
    if min_score is not None:
        query = query.where(TrustScore.total_score >= min_score)
    if max_score is not None:
        query = query.where(TrustScore.total_score <= max_score)
    if provider:
        query = query.where(
            Question.id.in_(
                select(AIResponse.question_id).where(
                    AIResponse.provider == provider, AIResponse.status == "success"
                )
            )
        )

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()

    column, direction = _SORT_MAP.get(sort, _SORT_MAP["newest"])
    query = query.order_by(column.desc() if direction == "desc" else column.asc())
    query = query.limit(limit).offset(offset)

    rows = db.execute(query).all()
    by_question = {}
    if rows:
        responses = db.scalars(
            select(AIResponse)
            .where(AIResponse.question_id.in_([q.id for q, _, _ in rows]), AIResponse.status == "success")
            .order_by(AIResponse.provider)
        )
        for response in responses:
            by_question.setdefault(response.question_id, []).append(response)
    items = []
    for question, trust_score, final_result in rows:
        successful_responses = by_question.get(question.id, [])
        items.append(
            HistoryItem(
                question_id=str(question.id),
                execution_mode=question.execution_mode,
                question=question.selected_question,
                answer_purpose=question.answer_purpose,
                question_type=question.question_type,
                verification_basis=question.verification_basis,
                status=question.status,
                providers=[r.provider for r in successful_responses],
                model_names=[r.model_name for r in successful_responses],
                trust_score=float(trust_score.total_score)
                if trust_score and trust_score.grade != "평가 불가"
                else None,
                grade=trust_score.grade if trust_score else None,
                summary=final_result.summary if final_result else None,
                tags=question.tags,
                created_at=question.created_at,
                completed_at=question.completed_at,
            )
        )

    return HistoryResponse(items=items, total=total, limit=limit, offset=offset)
