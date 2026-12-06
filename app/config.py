"""Settings come only from environment variables.

VibeHub injects DATABASE_URL when a Postgres component is linked to the service.
Nothing environment-specific is hardcoded here or in the Dockerfile.
"""

import os
import tempfile
from pathlib import Path

# The temp folder is writable by the unprivileged container user and on every laptop.
LOCAL_SQLITE_URL = "sqlite:///" + (Path(tempfile.gettempdir()) / "ceng413-tracker.db").as_posix()


def database_url() -> str:
    """SQLAlchemy URL for the app database.

    Without DATABASE_URL the app falls back to a local SQLite file so it runs on a
    laptop. That file lives on container disk, which is wiped on every restart, so
    on VibeHub a Postgres component must be linked.
    """
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        return LOCAL_SQLITE_URL
    # Postgres URLs arrive as postgres:// or postgresql://; SQLAlchemy needs the driver.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def database_label(url: str) -> str:
    """Short, secret-free description of the database for the page footer."""
    if url.startswith("postgresql"):
        return "PostgreSQL"
    if url == LOCAL_SQLITE_URL:
        return "local SQLite (not durable: link Postgres on VibeHub)"
    return url.split(":", 1)[0]
