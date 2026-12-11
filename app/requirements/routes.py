"""Requirement screens (FR-05..08): create under an epic, edit, filter, see linked tests.

The status on every page is derived from test results (app/execution/live_status.py);
a requirement has no status column, so nobody can type one in (FR-21).
Business analysts and project managers may change requirements; QA analysts get 403 (OPT-1).
"""

from fastapi import APIRouter, Request
from sqlalchemy.orm import Session

from app.auth.access import Access, Action, project_access
from app.auth.models import User
from app.auth.sessions import CurrentUser
from app.common import (
    FormText,
    SessionDep,
    ensure_not_archived,
    get_or_404,
    get_project_or_404,
    redirect_to,
    validate_required,
    validate_title,
)
from app.execution.live_status import case_live_status, latest_run, requirement_live_status
from app.projects.models import Epic, Project
from app.requirements.models import Requirement, requirements_of_project
from app.status import RequirementStatus
from app.web import templates

router = APIRouter()


def form_values(epic_id: str, title: str, description: str, acceptance_criteria: str) -> dict:
    return {
        "epic_id": epic_id.strip(),
        "title": title.strip(),
        "description": description.strip(),
        "acceptance_criteria": acceptance_criteria.strip(),
    }


def find_epic(project: Project, epic_id: str) -> Epic | None:
    """The epic with this id, but only if it belongs to the project."""
    return next((epic for epic in project.epics if str(epic.id) == epic_id), None)


def validate_requirement(project: Project, values: dict) -> str | None:
    """A requirement needs an epic of the same project, a title and acceptance criteria."""
    if find_epic(project, values["epic_id"]) is None:
        return "Pick an epic of this project."
    return validate_title(values["title"], "Title") or validate_required(
        values["acceptance_criteria"], "Acceptance criteria"
    )


def get_requirement_or_404(session: Session, requirement_id: int) -> Requirement:
    return get_or_404(session, Requirement, requirement_id, "Requirement")


def editable(session: Session, requirement: Requirement, user: User) -> Access:
    """403 unless the user may change requirements; 409 if the project is archived."""
    access = project_access(session, requirement.project, user, Action.EDIT_REQUIREMENTS)
    ensure_not_archived(requirement.project)
    return access


def render_list(
    request: Request,
    session: Session,
    project: Project,
    access: Access,
    *,
    epic_filter: str = "",
    status_filter: str = "",
    values: dict | None = None,
    error: str | None = None,
    status_code: int = 200,
):
    """The requirements tab: filters, the list with live statuses, and the add form."""
    rows = [(req, requirement_live_status(req)) for req in requirements_of_project(session, project.id)]
    total = len(rows)
    if epic_filter:
        rows = [(req, status) for req, status in rows if str(req.epic_id) == epic_filter]
    if status_filter:
        rows = [(req, status) for req, status in rows if status == status_filter]
    context = {
        "project": project,
        "access": access,
        "epics": project.epics_by_priority(),
        "statuses": list(RequirementStatus),
        "rows": rows,
        "total": total,
        "epic_filter": epic_filter,
        "status_filter": status_filter,
        "values": values or {},
        "error": error,
    }
    return templates.TemplateResponse(request, "requirements/list.html", context, status_code=status_code)


@router.get("/projects/{project_id}/requirements")
def list_requirements(
    request: Request, session: SessionDep, user: CurrentUser, project_id: int, epic: str = "", status: str = ""
):
    """FR-07: filter a project's requirements by epic and by (derived) status."""
    project = get_project_or_404(session, project_id)
    access = project_access(session, project, user)
    return render_list(request, session, project, access, epic_filter=epic, status_filter=status)


@router.post("/projects/{project_id}/requirements")
def create_requirement(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    project_id: int,
    epic_id: FormText = "",
    title: FormText = "",
    description: FormText = "",
    acceptance_criteria: FormText = "",
):
    """FR-05: a business analyst writes a requirement under an epic."""
    project = get_project_or_404(session, project_id)
    access = project_access(session, project, user, Action.EDIT_REQUIREMENTS)
    ensure_not_archived(project)
    values = form_values(epic_id, title, description, acceptance_criteria)
    error = validate_requirement(project, values)
    if error:
        return render_list(request, session, project, access, values=values, error=error, status_code=400)
    requirement = Requirement(
        epic=find_epic(project, values["epic_id"]),
        title=values["title"],
        description=values["description"],
        acceptance_criteria=values["acceptance_criteria"],
    )
    session.add(requirement)
    session.commit()
    return redirect_to(f"/requirements/{requirement.id}")


@router.get("/requirements/{requirement_id}")
def requirement_detail(request: Request, session: SessionDep, user: CurrentUser, requirement_id: int):
    """FR-08: the requirement with its linked test cases and each one's latest result."""
    requirement = get_requirement_or_404(session, requirement_id)
    cases = [(case, case_live_status(case), latest_run(case)) for case in requirement.test_cases]
    context = {
        "project": requirement.project,
        "access": project_access(session, requirement.project, user),
        "requirement": requirement,
        "status": requirement_live_status(requirement),
        "cases": cases,
    }
    return templates.TemplateResponse(request, "requirements/detail.html", context)


def render_form(request: Request, requirement: Requirement, values: dict, error: str | None, status_code: int = 200):
    context = {
        "requirement": requirement,
        "epics": requirement.project.epics_by_priority(),
        "values": values,
        "error": error,
    }
    return templates.TemplateResponse(request, "requirements/form.html", context, status_code=status_code)


@router.get("/requirements/{requirement_id}/edit")
def edit_requirement_form(request: Request, session: SessionDep, user: CurrentUser, requirement_id: int):
    requirement = get_requirement_or_404(session, requirement_id)
    editable(session, requirement, user)
    values = form_values(
        str(requirement.epic_id), requirement.title, requirement.description, requirement.acceptance_criteria
    )
    return render_form(request, requirement, values, None)


@router.post("/requirements/{requirement_id}/edit")
def update_requirement(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    requirement_id: int,
    epic_id: FormText = "",
    title: FormText = "",
    description: FormText = "",
    acceptance_criteria: FormText = "",
):
    """FR-06: edit a requirement and its acceptance criteria; it may move to another epic."""
    requirement = get_requirement_or_404(session, requirement_id)
    editable(session, requirement, user)
    project = requirement.project
    values = form_values(epic_id, title, description, acceptance_criteria)
    error = validate_requirement(project, values)
    if error:
        return render_form(request, requirement, values, error, status_code=400)
    requirement.epic = find_epic(project, values["epic_id"])
    requirement.title = values["title"]
    requirement.description = values["description"]
    requirement.acceptance_criteria = values["acceptance_criteria"]
    session.commit()
    return redirect_to(f"/requirements/{requirement.id}")


@router.post("/requirements/{requirement_id}/delete")
def delete_requirement(session: SessionDep, user: CurrentUser, requirement_id: int):
    """OPT-1 example from the brief: a QA analyst may not delete a requirement (403).

    Its links to test cases and sprints go with it; the test cases themselves stay.
    """
    requirement = get_requirement_or_404(session, requirement_id)
    editable(session, requirement, user)
    project_id = requirement.project.id
    session.delete(requirement)
    session.commit()
    return redirect_to(f"/projects/{project_id}/requirements")
