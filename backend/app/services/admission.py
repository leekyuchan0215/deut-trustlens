import logging
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from sqlalchemy import Engine, select, text, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.models import Question
from app.services.demo import resolve

_submission_lock = Lock()
_ACTIVE = ("queued", "processing")
_BUSY = "이 데이터베이스를 사용하는 TrustLens 서버가 이미 실행 중입니다."


@contextmanager
def server_ownership(engine: Engine) -> Iterator[None]:
    """Hold one process lock per DB for the lifetime of BackgroundTasks."""
    if engine.dialect.name == "sqlite":
        database = engine.url.database
        if not database or database == ":memory:":
            yield
            return
        # A separate file keeps the application DB writable. Closing it (even
        # on process exit) releases the lock without deleting any user data.
        lock_path = str(Path(database).resolve()) + ".lock"
        with closing(sqlite3.connect(lock_path, timeout=0)) as lock:
            try:
                lock.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as exc:
                if exc.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                    raise RuntimeError(_BUSY) from None
                raise
            yield
    else:
        with engine.connect() as connection:
            # Never return a session-level advisory lock to the pool.
            connection.detach()
            if not connection.scalar(text("SELECT pg_try_advisory_lock(847251904)")):
                raise RuntimeError(_BUSY)
            connection.commit()
            yield


def recover_interrupted(engine: Engine) -> None:
    """Only run after acquiring ownership, before accepting new requests."""
    now = datetime.now(UTC)
    with engine.begin() as connection:
        result = connection.execute(
            update(Question)
            .where(Question.status.in_(_ACTIVE))
            .values(
                status="failed",
                error_code="ANALYSIS_INTERRUPTED",
                error_message="서버가 종료되어 분석이 중단되었습니다. 다시 분석할 수 있습니다.",
                updated_at=now,
                completed_at=now,
                estimated_remaining_seconds=None,
            )
        )
        if result.rowcount:
            logging.getLogger(__name__).warning("interrupted_analyses count=%d", result.rowcount)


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
            Question.status.in_(_ACTIVE),
        )
        .limit(1)
    )
    # Serialize check and insertion in the single-process local server.
    with _submission_lock:
        if db.scalar(active):
            raise ApiError("ALREADY_RUNNING", "동일한 질문을 처리하고 있습니다.", 409)
        db.add(question)
        db.commit()
