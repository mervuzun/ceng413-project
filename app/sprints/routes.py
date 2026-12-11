"""Sprint screens (FR-14..17): create and edit, add and remove requirements, move through states.

States only move forward (planned -> active -> closed). A closed sprint is a record of
what happened, so nothing in it can change any more (the server answers 409).
Only the project manager plans sprints; other members can see them (OPT-1).
"""

from datetime import date

from fastapi import APIRouter, HTTPException, Request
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
    validate_title,
)
from app.execution.live_status import requirement_live_status
from app.projects.models import Project
from app.requirements.models import requirements_of_project
from app.sprints.models import Sprint, SprintState, sprints_of_project
from app.web import templates

router = APIRouter()


def get_sprint_or_404(session: Session, sprint_id: int) -> Sprint:
    return get_or_404(session, Sprint, sprint_id, "Sprint")


def ensure_changeable(session: Session, sprint: Sprint, user: User) -> Access:
    """Only the PM may change a sprint; never in an archived project or a closed sprint."""
    access = project_access(session, sprint.project, user, Action.MANAGE_PROJECT)
    ensure_not_archived(sprint.project)
    if sprint.state == SprintState.CLOSED:
        raise HTTPException(status_code=409, detail="Sprint is closed; it can no longer change")
    return access


def form_values(name: str, goal: str, start_date: str, end_date: str) -> dict:
    return {"name": name.strip(), "goal": goal.strip(), "start_date": start_date.strip(), "end_date": end_date.strip()}


def validate_sprint(values: dict) -> str | None:
    """A sprint needs a name and a start and end date, the end not before the start."""
    error = validate_title(values["name"], "Name")
    if error:
        return error
    try:
        start = date.fromisoformat(values["start_date"])
        end = date.fromisoformat(values["end_date"])
    except ValueError:
        return "Start and end date are required (YYYY-MM-DD)."
    if end < start:
        return "The end date cannot be before the start date."
    return None


def apply_values(sprint: Sprint, values: dict) -> None:
    """Copy validated form values onto the sprint."""
    sprint.name = values["name"]
    sprint.goal = values["goal"]
    sprint.start_date = date.fromisoformat(values["start_date"])
    sprint.end_date = date.fromisoformat(values["end_date"])


# --- Sprints --------------------------------------------------------------------------


def render_list(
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
        "sprints": sprints_of_project(session, project.id),
        "values": values or {},
        "error": error,
    }
    return templates.TemplateResponse(request, "sprints/list.html", context, status_code=status_code)


@router.get("/projects/{project_id}/sprints")
def list_sprints(request: Request, session: SessionDep, user: CurrentUser, project_id: int):
    project = get_project_or_404(session, project_id)
    return render_list(request, session, project, project_access(session, project, user))


@router.post("/projects/{project_id}/sprints")
def create_sprint(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    project_id: int,
    name: FormText = "",
    goal: FormText = "",
    start_date: FormText = "",
    end_date: FormText = "",
):
    """FR-14: the PM opens a sprint. Every new sprint starts as planned."""
    project = get_project_or_404(session, project_id)
    access = project_access(session, project, user, Action.MANAGE_PROJECT)
    ensure_not_archived(project)
    values = form_values(name, goal, start_date, end_date)
    error = validate_sprint(values)
    if error:
        return render_list(request, session, project, access, values=values, error=error, status_code=400)
    sprint = Sprint(project=project, state=SprintState.PLANNED.value)
    apply_values(sprint, values)
    session.add(sprint)
    session.commit()
    return redirect_to(f"/sprints/{sprint.id}")


def render_sprint(
    request: Request,
    session: Session,
    sprint: Sprint,
    access: Access,
    *,
    error: str | None = None,
    status_code: int = 200,
):
    """The sprint page: its requirements with live status, and the form to add more."""
    in_sprint = {requirement.id for requirement in sprint.requirements}
    addable = [r for r in requirements_of_project(session, sprint.project_id) if r.id not in in_sprint]
    context = {
        "project": sprint.project,
        "access": access,
        "sprint": sprint,
        "editable": access.manage and sprint.state != SprintState.CLOSED,
        "rows": [(requirement, requirement_live_status(requirement)) for requirement in sprint.requirements],
        "addable": addable,
        "error": error,
    }
    return templates.TemplateResponse(request, "sprints/detail.html", context, status_code=status_code)


@router.get("/sprints/{sprint_id}")
def sprint_detail(request: Request, session: SessionDep, user: CurrentUser, sprint_id: int):
    sprint = get_sprint_or_404(session, sprint_id)
    return render_sprint(request, session, sprint, project_access(session, sprint.project, user))


@router.get("/sprints/{sprint_id}/edit")
def edit_sprint_form(request: Request, session: SessionDep, user: CurrentUser, sprint_id: int):
    sprint = get_sprint_or_404(session, sprint_id)
    ensure_changeable(session, sprint, user)
    values = form_values(sprint.name, sprint.goal, sprint.start_date.isoformat(), sprint.end_date.isoformat())
    return templates.TemplateResponse(
        request, "sprints/form.html", {"sprint": sprint, "values": values, "error": None}
    )


@router.post("/sprints/{sprint_id}/edit")
def update_sprint(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    sprint_id: int,
    name: FormText = "",
    goal: FormText = "",
    start_date: FormText = "",
    end_date: FormText = "",
):
    """FR-14: edit name, goal and dates (not after the sprint is closed)."""
    sprint = get_sprint_or_404(session, sprint_id)
    ensure_changeable(session, sprint, user)
    values = form_values(name, goal, start_date, end_date)
    error = validate_sprint(values)
    if error:
        return templates.TemplateResponse(
            request, "sprints/form.html", {"sprint": sprint, "values": values, "error": error}, status_code=400
        )
    apply_values(sprint, values)
    session.commit()
    return redirect_to(f"/sprints/{sprint.id}")


@router.post("/sprints/{sprint_id}/advance")
def advance_sprint(session: SessionDep, user: CurrentUser, sprint_id: int):
    """FR-17: planned -> active (start the sprint), active -> closed (close it)."""
    sprint = get_sprint_or_404(session, sprint_id)
    ensure_changeable(session, sprint, user)  # a closed sprint has no next state
    sprint.state = sprint.next_state.value
    session.commit()
    return redirect_to(f"/sprints/{sprint.id}")


# --- Requirements in the sprint -------------------------------------------------------


@router.post("/sprints/{sprint_id}/requirements")
def add_requirement(
    request: Request, session: SessionDep, user: CurrentUser, sprint_id: int, requirement_id: FormText = ""
):
    """FR-15: put a requirement of the same project into the sprint."""
    sprint = get_sprint_or_404(session, sprint_id)
    access = ensure_changeable(session, sprint, user)
    requirement = next(
        (r for r in requirements_of_project(session, sprint.project_id) if str(r.id) == requirement_id.strip()),
        None,
    )
    if requirement is None:
        error = "Pick a requirement of this project."
        return render_sprint(request, session, sprint, access, error=error, status_code=400)
    if requirement not in sprint.requirements:
        sprint.requirements.append(requirement)
        session.commit()
    return redirect_to(f"/sprints/{sprint.id}")


@router.post("/sprints/{sprint_id}/requirements/{requirement_id}/remove")
def remove_requirement(session: SessionDep, user: CurrentUser, sprint_id: int, requirement_id: int):
    """FR-16: take a requirement out of the sprint. The requirement itself stays."""
    sprint = get_sprint_or_404(session, sprint_id)
    ensure_changeable(session, sprint, user)
    sprint.requirements = [r for r in sprint.requirements if r.id != requirement_id]
    session.commit()
    return redirect_to(f"/sprints/{sprint.id}")
