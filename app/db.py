"""Database engine, session factory and the declarative base for all models."""

from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import Engine, create_engine, event, inspect, text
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


def ensure_user_email_column(target: Engine) -> None:
    """Add users.email and its unique index to a users table made before the column existed.

    create_all creates missing tables but never adds a column to a table that exists, and the
    live Postgres has had `users` since OPT-1. Runs at startup after create_all. When the column
    and the index are already there it sends no SQL at all, so restarts change nothing.

    The column is nullable with no default: older accounts keep NULL, and Postgres only changes
    the table definition (no row is rewritten). A unique index allows many NULLs on both databases.
    """
    found = inspect(target)
    has_column = "email" in {column["name"] for column in found.get_columns("users")}
    has_index = "ix_users_email" in {index["name"] for index in found.get_indexes("users")}
    if has_column and has_index:
        return
    with target.begin() as connection:
        if target.dialect.name == "postgresql":
            # If another query holds the table, give up after 5 s: startup fails and the
            # old pod keeps serving, instead of new requests queueing behind the ALTER.
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            # IF NOT EXISTS: two pods starting at once cannot fail on each other's change.
            connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS email VARCHAR(254)"))
        elif not has_column:
            # SQLite has no ADD COLUMN IF NOT EXISTS (hence the check above), and no UNIQUE here.
            connection.execute(text("ALTER TABLE users ADD COLUMN email VARCHAR(254)"))
        connection.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)"))


DATABASE_URL = database_url()
engine = make_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    with SessionLocal() as session:
        yield session
