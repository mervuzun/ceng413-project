"""Screens for projects and epics (FR-01..04): create, edit, archive, epics with priority.

The GET-page / POST-redirect pattern and the shared helpers are in app/common.py.
Who may do what is decided in app/auth/access.py (OPT-1): every route asks it first.
"""

from fastapi import APIRouter, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.access import Access, Action, project_access
from app.auth.models import ROLE_LABELS, ProjectMember, Role, User
from app.auth.sessions import CurrentUser
from app.common import (
    FormText,
    SessionDep,
    ensure_not_archived,
    get_or_404,
    get_project_or_404,
    redirect_to,
    validate_title,
)
from app.execution.live_status import requirement_live_status
from app.projects.models import Epic, Priority, Project
from app.requirements.models import requirements_of_project
from app.sprints.models import SprintState, sprints_of_project
from app.status import RequirementStatus
from app.testcases.models import cases_of_project
from app.web import templates

router = APIRouter()


def validate_priority(value: str) -> str | None:
    if value not in {priority.value for priority in Priority}:
        return "Pick a priority from the list."
    return None


# --- Projects ---------------------------------------------------------------


@router.get("/projects")
def list_projects(request: Request, session: SessionDep, user: CurrentUser, archived: bool = False):
    """The projects the user is a member of, with their role in each."""
    query = (
        select(Project, ProjectMember.role)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user.id, Project.archived == archived)
        .order_by(Project.name)
    )
    rows = [(project, ROLE_LABELS[Role(role)]) for project, role in session.execute(query)]
    return templates.TemplateResponse(request, "projects/list.html", {"rows": rows, "archived": archived})


@router.get("/projects/new")
def new_project_form(request: Request, user: CurrentUser):
    return templates.TemplateResponse(
        request, "projects/form.html", {"project": None, "values": {}, "error": None}
    )


@router.post("/projects")
def create_project(
    request: Request, session: SessionDep, user: CurrentUser, name: FormText = "", description: FormText = ""
):
    """FR-01. Whoever creates a project becomes its project manager."""
    values = {"name": name.strip(), "description": description.strip()}
    error = validate_title(values["name"], "Name")
    if error:
        return templates.TemplateResponse(
            request, "projects/form.html", {"project": None, "values": values, "error": error}, status_code=400
        )
    project = Project(name=values["name"], description=values["description"])
    session.add_all([project, ProjectMember(project=project, user=user, role=Role.PM.value)])
    session.commit()
    return redirect_to(f"/projects/{project.id}")


def overview(session: Session, project: Project) -> dict:
    """Numbers for the top of the project page, all derived from stored results."""
    statuses = [requirement_live_status(r) for r in requirements_of_project(session, project.id)]
    counts = {status.value: statuses.count(status) for status in RequirementStatus}
    total = len(statuses)
    sprints = sprints_of_project(session, project.id)
    return {
        "total": total,
        "counts": counts,
        "percent": {key: round(100 * value / total) if total else 0 for key, value in counts.items()},
        "cases": len(cases_of_project(session, project.id)),
        "active_sprint": next((s for s in sprints if s.state == SprintState.ACTIVE), None),
    }


def render_detail(
    request: Request,
    session: Session,
    project: Project,
    access: Access,
    *,
    values: dict | None = None,
    error: str | None = None,
    status_code: int = 200,
):
    context = {
        "project": project,
        "access": access,
        "stats": overview(session, project),
        "priorities": list(Priority),
        "values": values or {},
        "error": error,
    }
    return templates.TemplateResponse(request, "projects/detail.html", context, status_code=status_code)


@router.get("/projects/{project_id}")
def project_detail(request: Request, session: SessionDep, user: CurrentUser, project_id: int):
    project = get_project_or_404(session, project_id)
    return render_detail(request, session, project, project_access(session, project, user))


@router.get("/projects/{project_id}/edit")
def edit_project_form(request: Request, session: SessionDep, user: CurrentUser, project_id: int):
    project = get_project_or_404(session, project_id)
    project_access(session, project, user, Action.MANAGE_PROJECT)
    ensure_not_archived(project)
    values = {"name": project.name, "description": project.description}
    return templates.TemplateResponse(
        request, "projects/form.html", {"project": project, "values": values, "error": None}
    )


@router.post("/projects/{project_id}/edit")
def update_project(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    project_id: int,
    name: FormText = "",
    description: FormText = "",
):
    """FR-02."""
    project = get_project_or_404(session, project_id)
    project_access(session, project, user, Action.MANAGE_PROJECT)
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
def toggle_archive(session: SessionDep, user: CurrentUser, project_id: int):
    """FR-03: archive an active project, or restore an archived one."""
    project = get_project_or_404(session, project_id)
    project_access(session, project, user, Action.MANAGE_PROJECT)
    project.archived = not project.archived
    session.commit()
    return redirect_to(f"/projects/{project.id}")


# --- Epics ------------------------------------------------------------------


@router.post("/projects/{project_id}/epics")
def create_epic(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    project_id: int,
    title: FormText = "",
    description: FormText = "",
    priority: FormText = Priority.MEDIUM.value,
):
    """FR-04."""
    project = get_project_or_404(session, project_id)
    access = project_access(session, project, user, Action.MANAGE_PROJECT)
    ensure_not_archived(project)
    values = {"title": title.strip(), "description": description.strip(), "priority": priority}
    error = validate_title(values["title"], "Title") or validate_priority(priority)
    if error:
        return render_detail(request, session, project, access, values=values, error=error, status_code=400)
    session.add(Epic(project=project, **values))
    session.commit()
    return redirect_to(f"/projects/{project.id}")


def get_epic_or_404(session: Session, epic_id: int) -> Epic:
    return get_or_404(session, Epic, epic_id, "Epic")


def epic_page(request: Request, epic: Epic, values: dict, error: str | None, status_code: int = 200):
    context = {"epic": epic, "priorities": list(Priority), "values": values, "error": error}
    return templates.TemplateResponse(request, "projects/epic_form.html", context, status_code=status_code)


def manage_epic(session: Session, epic: Epic, user: User) -> None:
    project_access(session, epic.project, user, Action.MANAGE_PROJECT)
    ensure_not_archived(epic.project)


@router.get("/epics/{epic_id}/edit")
def edit_epic_form(request: Request, session: SessionDep, user: CurrentUser, epic_id: int):
    epic = get_epic_or_404(session, epic_id)
    manage_epic(session, epic, user)
    values = {"title": epic.title, "description": epic.description, "priority": epic.priority}
    return epic_page(request, epic, values, None)


@router.post("/epics/{epic_id}/edit")
def update_epic(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    epic_id: int,
    title: FormText = "",
    description: FormText = "",
    priority: FormText = "",
):
    epic = get_epic_or_404(session, epic_id)
    manage_epic(session, epic, user)
    values = {"title": title.strip(), "description": description.strip(), "priority": priority}
    error = validate_title(values["title"], "Title") or validate_priority(priority)
    if error:
        return epic_page(request, epic, values, error, status_code=400)
    epic.title = values["title"]
    epic.description = values["description"]
    epic.priority = priority
    session.commit()
    return redirect_to(f"/projects/{epic.project_id}")
