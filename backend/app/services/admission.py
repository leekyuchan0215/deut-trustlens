from threading import Lock

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.models import Question
from app.services.demo import resolve

_submission_lock = Lock()


def check_mode() -> None:
    settings = get_settings()
    if not settings.use_mock and (
        not settings.database_url.startswith("postgresql")
        or not settings.openai_api_key
        or not settings.tavily_api_key
        or settings.judge_provider not in ("", "gpt", "claude", "gemini", "openrouter")
        or (settings.judge_provider == "openrouter" and not settings.openrouter_api_key)
        or (
            settings.judge_provider == "claude"
            and not (settings.anthropic_api_key or settings.openrouter_api_key)
        )
        or (
            settings.judge_provider == "gemini"
            and not (settings.gemini_api_key or settings.openrouter_api_key)
        )
    ):
        raise ApiError(
            "REAL_UNAVAILABLE",
            "Real 모드에는 PostgreSQL, OpenAI 및 Tavily와 선택한 Judge 설정이 필요합니다.",
            503,
        )


def enqueue(db: Session, question: Question) -> None:
    text, purpose = question.selected_question, question.answer_purpose
    check_mode()
    mock = get_settings().use_mock
    if mock:
        resolve(text)
    active = (
        select(Question.id)
        .where(
            Question.selected_question == text,
            Question.answer_purpose == purpose,
            Question.execution_mode == ("mock" if mock else "real"),
            Question.status.in_(["queued", "processing"]),
        )
        .limit(1)
    )
    # Serialize check and insertion in the single-process local server.
    with _submission_lock:
        if db.scalar(active):
            raise ApiError("ALREADY_RUNNING", "동일한 질문을 처리하고 있습니다.", 409)
        db.add(question)
        db.commit()
