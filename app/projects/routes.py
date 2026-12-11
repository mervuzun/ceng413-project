"""Screens for projects and epics (FR-01..04): create, edit, archive, epics with priority.

The GET-page / POST-redirect pattern and the shared helpers are in app/common.py.
"""

from fastapi import APIRouter, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.common import (
    FormText,
    SessionDep,
    ensure_not_archived,
    get_or_404,
    get_project_or_404,
    redirect_to,
    validate_title,
)
from app.projects.models import Epic, Priority, Project
from app.web import templates

router = APIRouter()


def validate_priority(value: str) -> str | None:
    if value not in {priority.value for priority in Priority}:
        return "Pick a priority from the list."
    return None


# --- Projects ---------------------------------------------------------------


@router.get("/projects")
def list_projects(request: Request, session: SessionDep, archived: bool = False):
    query = (
        select(Project)
        .where(Project.archived == archived)
        .options(selectinload(Project.epics))
        .order_by(Project.name)
    )
    projects = session.scalars(query).all()
    return templates.TemplateResponse(
        request, "projects/list.html", {"projects": projects, "archived": archived}
    )


@router.get("/projects/new")
def new_project_form(request: Request):
    return templates.TemplateResponse(
        request, "projects/form.html", {"project": None, "values": {}, "error": None}
    )


@router.post("/projects")
def create_project(request: Request, session: SessionDep, name: FormText = "", description: FormText = ""):
    values = {"name": name.strip(), "description": description.strip()}
    error = validate_title(values["name"], "Name")
    if error:
        return templates.TemplateResponse(
            request, "projects/form.html", {"project": None, "values": values, "error": error}, status_code=400
        )
    project = Project(name=values["name"], description=values["description"])
    session.add(project)
    session.commit()
    return redirect_to(f"/projects/{project.id}")


@router.get("/projects/{project_id}")
def project_detail(request: Request, session: SessionDep, project_id: int):
    project = get_project_or_404(session, project_id)
    return templates.TemplateResponse(
        request,
        "projects/detail.html",
        {"project": project, "priorities": list(Priority), "values": {}, "error": None},
    )


@router.get("/projects/{project_id}/edit")
def edit_project_form(request: Request, session: SessionDep, project_id: int):
    project = get_project_or_404(session, project_id)
    ensure_not_archived(project)
    values = {"name": project.name, "description": project.description}
    return templates.TemplateResponse(
        request, "projects/form.html", {"project": project, "values": values, "error": None}
    )


@router.post("/projects/{project_id}/edit")
def update_project(
    request: Request, session: SessionDep, project_id: int, name: FormText = "", description: FormText = ""
):
    project = get_project_or_404(session, project_id)
    ensure_not_archived(project)
    values = {"name": name.strip(), "description": description.strip()}
    error = validate_title(values["name"], "Name")
    if error:
        return templates.TemplateResponse(
            request, "projects/form.html", {"project": project, "values": values, "error": error}, status_code=400
        )
    project.name = values["name"]
    project.description = values["description"]
    session.commit()
    return redirect_to(f"/projects/{project.id}")


@router.post("/projects/{project_id}/archive")
def toggle_archive(session: SessionDep, project_id: int):
    """Archive an active project, or restore an archived one."""
    project = get_project_or_404(session, project_id)
    project.archived = not project.archived
    session.commit()
    return redirect_to(f"/projects/{project.id}")


# --- Epics ------------------------------------------------------------------


@router.post("/projects/{project_id}/epics")
def create_epic(
    request: Request,
    session: SessionDep,
    project_id: int,
    title: FormText = "",
    description: FormText = "",
    priority: FormText = Priority.MEDIUM.value,
):
    project = get_project_or_404(session, project_id)
    ensure_not_archived(project)
    values = {"title": title.strip(), "description": description.strip(), "priority": priority}
    error = validate_title(values["title"], "Title") or validate_priority(priority)
    if error:
        return templates.TemplateResponse(
            request,
            "projects/detail.html",
            {"project": project, "priorities": list(Priority), "values": values, "error": error},
            status_code=400,
        )
    session.add(Epic(project=project, **values))
    session.commit()
    return redirect_to(f"/projects/{project.id}")


def get_epic_or_404(session: Session, epic_id: int) -> Epic:
    return get_or_404(session, Epic, epic_id, "Epic")


@router.get("/epics/{epic_id}/edit")
def edit_epic_form(request: Request, session: SessionDep, epic_id: int):
    epic = get_epic_or_404(session, epic_id)
    ensure_not_archived(epic.project)
    values = {"title": epic.title, "description": epic.description, "priority": epic.priority}
    return templates.TemplateResponse(
        request,
        "projects/epic_form.html",
        {"epic": epic, "priorities": list(Priority), "values": values, "error": None},
    )


@router.post("/epics/{epic_id}/edit")
def update_epic(
    request: Request,
    session: SessionDep,
    epic_id: int,
    title: FormText = "",
    description: FormText = "",
    priority: FormText = "",
):
    epic = get_epic_or_404(session, epic_id)
    ensure_not_archived(epic.project)
    values = {"title": title.strip(), "description": description.strip(), "priority": priority}
    error = validate_title(values["title"], "Title") or validate_priority(priority)
    if error:
        return templates.TemplateResponse(
            request,
            "projects/epic_form.html",
            {"epic": epic, "priorities": list(Priority), "values": values, "error": error},
            status_code=400,
        )
    epic.title = values["title"]
    epic.description = values["description"]
    epic.priority = priority
    session.commit()
    return redirect_to(f"/projects/{epic.project_id}")
