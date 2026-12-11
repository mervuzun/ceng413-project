"""Database engine, session factory and the declarative base for all models."""

from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import database_url

# Longest name or title any table accepts; forms check it before saving.
TITLE_MAX = 200


def utc_now() -> datetime:
    """Default for created_at / executed_at columns."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Every model inherits from this, so create_all() sees every table."""


def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """SQLite ignores foreign keys unless each connection asks for them.

    With them on, local runs and tests apply ON DELETE CASCADE / SET NULL the way Postgres
    does. Otherwise a deleted step's results keep its old id, and SQLite can give that id
    to the next new step, which would then show the old step's result.
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        kwargs: dict = {"connect_args": {"check_same_thread": False}}
        if url in ("sqlite://", "sqlite:///:memory:"):
            # One shared connection, otherwise each connection sees its own empty DB (tests).
            kwargs["poolclass"] = StaticPool
        sqlite_engine = create_engine(url, **kwargs)
        event.listen(sqlite_engine, "connect", enable_sqlite_foreign_keys)
        return sqlite_engine
    # pool_pre_ping replaces connections broken by a Postgres restart instead of failing a request.
    return create_engine(url, pool_pre_ping=True)


DATABASE_URL = database_url()
engine = make_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    with SessionLocal() as session:
        yield session
