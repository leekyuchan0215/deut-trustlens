"""SQLite DDL compatibility for Demo only. Alembic owns PostgreSQL."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import event
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.schema import CreateColumn

from app.db.base import Base


@compiles(JSONB, "sqlite")
def json_type(*args, **kwargs):
    return "JSON"


@compiles(TSVECTOR, "sqlite")
def vector_type(*args, **kwargs):
    return "TEXT"


@compiles(CreateColumn, "sqlite")
def local_column(element, compiler, **kwargs):
    if element.element.name == "search_vector":
        return "search_vector TEXT"
    return (
        compiler.visit_create_column(element, **kwargs)
        .replace("::jsonb", "")
        .replace("DEFAULT NOW()", "DEFAULT (NOW())")
        .replace("DEFAULT gen_random_uuid()", "DEFAULT (gen_random_uuid())")
        .replace(" UUID", " CHAR(32)")
    )


def configure(engine):
    @event.listens_for(engine, "connect")
    def connect(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.create_function("gen_random_uuid", 0, lambda: uuid4().hex)
        connection.create_function("NOW", 0, lambda: datetime.now(UTC).isoformat())

    Base.metadata.create_all(engine)
