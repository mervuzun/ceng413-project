"""Helpers that every block's routes share: the session dependency, form checks, 404s, redirects.

Pattern used by every block: GET shows a page, POST validates the form, saves and
redirects (303) to the result, or shows the page again with an error (400).
"""

from typing import Annotated

from fastapi import Depends, Form, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.db import TITLE_MAX, get_session
from app.projects.models import Project

SessionDep = Annotated[Session, Depends(get_session)]
FormText = Annotated[str, Form()]


def validate_title(value: str, field: str) -> str | None:
    """Return an error message, or None when the value is fine."""
    if not value:
        return f"{field} is required."
    if len(value) > TITLE_MAX:
        return f"{field} must be at most {TITLE_MAX} characters."
    return None


def validate_required(value: str, field: str) -> str | None:
    """For long text (acceptance criteria, step action): required, no length limit."""
    return None if value else f"{field} is required."


def get_or_404[T](session: Session, model: type[T], object_id: int, label: str) -> T:
    """Load a row by id, or answer 404 with "<label> not found"."""
    row = session.get(model, object_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"{label} not found")
    return row


def get_project_or_404(session: Session, project_id: int) -> Project:
    return get_or_404(session, Project, project_id, "Project")


def ensure_not_archived(project: Project) -> None:
    """Archived projects are read-only until they are restored: nothing in them may change."""
    if project.archived:
        raise HTTPException(status_code=409, detail="Project is archived; restore it first")


def redirect_to(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)
