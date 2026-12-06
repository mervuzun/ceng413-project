"""Shared Jinja2 templates. Autoescaping is on for .html files, which blocks HTML injection."""

from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.config import database_label
from app.db import DATABASE_URL


def _page_globals(request: Request) -> dict:
    """Values every page can use (the footer shows which database is in use)."""
    return {"database": database_label(DATABASE_URL)}


templates = Jinja2Templates(
    directory=Path(__file__).parent / "templates", context_processors=[_page_globals]
)
