"""Sign up, sign in, sign out, and the Members tab of a project (OPT-1)."""

import re
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.access import Action, project_access
from app.auth.models import NAME_MAX, ROLE_LABELS, ProjectMember, Role, User
from app.auth.security import hash_password, verify_password, waste_equal_time
from app.auth.sessions import CurrentUser, OptionalUser, end_session, start_session
from app.common import FormText, SessionDep, ensure_not_archived, get_project_or_404, redirect_to
from app.projects.models import Project
from app.web import templates

router = APIRouter()

# Password fields default to None, not "": no password literal appears in the code (bandit B107).
SecretField = Annotated[str | None, Form()]

USERNAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{2,31}")
PASSWORD_MIN, PASSWORD_MAX = 8, 128
# What each role may do, shown on the Members tab and the sign-up page.
ROLE_HELP = {
    Role.PM: "Everything in the project: epics, sprints, members, and the work of the other roles.",
    Role.ANALYST: "Writes, edits and deletes requirements.",
    Role.QA: "Writes test cases and their steps, links them to requirements, runs tests.",
}


def safe_next(target: str) -> str:
    """Only go back to a page of this site after login (no open redirect to another site)."""
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return "/projects"


# --- Sign in, sign up, sign out ---------------------------------------------------


def render_login(request: Request, values: dict, error: str | None = None, status_code: int = 200):
    return templates.TemplateResponse(
        request, "auth/login.html", {"values": values, "error": error}, status_code=status_code
    )


@router.get("/login")
def login_form(request: Request, user: OptionalUser, next: str = "/projects"):  # noqa: A002 (query parameter name)
    if user is not None:
        return redirect_to(safe_next(next))
    return render_login(request, {"next": safe_next(next)})


@router.post("/login")
def login(
    request: Request,
    session: SessionDep,
    username: FormText = "",
    password: SecretField = None,
    next: FormText = "/projects",  # noqa: A002 (form field name)
):
    password = password or ""
    values = {"username": username.strip().lower(), "next": safe_next(next)}
    user = session.scalars(select(User).where(User.username == values["username"])).first()
    if user is None:
        waste_equal_time(password)
    if user is None or not verify_password(password, user.password_hash):
        # Same message either way: the page does not tell which usernames exist.
        return render_login(request, values, "Wrong username or password.", status_code=400)
    response = redirect_to(values["next"])
    start_session(request, response, session, user)
    return response


def validate_signup(values: dict, password: str, confirm: str) -> str | None:
    if not USERNAME_PATTERN.fullmatch(values["username"]):
        return "Username: 3 to 32 characters, using letters, digits, dot, dash or underscore."
    if not values["display_name"]:
        return "Full name is required."
    if len(values["display_name"]) > NAME_MAX:
        return f"Full name must be at most {NAME_MAX} characters."
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        return f"Password must be {PASSWORD_MIN} to {PASSWORD_MAX} characters."
    if password != confirm:
        return "The two passwords do not match."
    return None


def render_signup(request: Request, values: dict, error: str | None = None, status_code: int = 200):
    return templates.TemplateResponse(
        request, "auth/register.html", {"values": values, "error": error}, status_code=status_code
    )


@router.get("/register")
def signup_form(request: Request, user: OptionalUser):
    if user is not None:
        return redirect_to("/projects")
    return render_signup(request, {})


@router.post("/register")
def signup(
    request: Request,
    session: SessionDep,
    username: FormText = "",
    display_name: FormText = "",
    password: SecretField = None,
    confirm: SecretField = None,
):
    password, confirm = password or "", confirm or ""
    values = {"username": username.strip().lower(), "display_name": display_name.strip()}
    error = validate_signup(values, password, confirm)
    if error:
        return render_signup(request, values, error, status_code=400)
    user = User(password_hash=hash_password(password), **values)
    session.add(user)
    try:
        session.commit()
    except IntegrityError:  # the unique index on username
        session.rollback()
        return render_signup(request, values, "That username is taken.", status_code=400)
    response = redirect_to("/projects")
    start_session(request, response, session, user)
    return response


@router.post("/logout")
def logout(request: Request, session: SessionDep):
    response = redirect_to("/login")
    end_session(request, response, session)
    return response


# --- Members of a project ------------------------------------------------------------


def members_of(session: Session, project: Project) -> list[ProjectMember]:
    """Project managers first, then analysts, then QA; by name inside each role."""
    order = {role.value: rank for rank, role in enumerate(Role)}
    rows = session.scalars(select(ProjectMember).where(ProjectMember.project_id == project.id)).all()
    return sorted(rows, key=lambda m: (order[m.role], m.user.display_name.lower()))


def render_members(
    request: Request,
    session: Session,
    project: Project,
    user: User,
    *,
    values: dict | None = None,
    error: str | None = None,
    status_code: int = 200,
):
    context = {
        "project": project,
        "access": project_access(session, project, user),
        "members": members_of(session, project),
        "roles": [(role, ROLE_LABELS[role], ROLE_HELP[role]) for role in Role],
        "me": user,
        "values": values or {},
        "error": error,
    }
    return templates.TemplateResponse(request, "auth/members.html", context, status_code=status_code)


def pm_count(session: Session, project: Project) -> int:
    query = select(ProjectMember).where(ProjectMember.project_id == project.id, ProjectMember.role == Role.PM.value)
    return len(session.scalars(query).all())


@router.get("/projects/{project_id}/members")
def list_members(request: Request, session: SessionDep, user: CurrentUser, project_id: int):
    project = get_project_or_404(session, project_id)
    return render_members(request, session, project, user)


@router.post("/projects/{project_id}/members")
def add_member(
    request: Request, session: SessionDep, user: CurrentUser, project_id: int, username: FormText = "", role: FormText = ""
):
    """The project manager adds a registered user to the project with one role."""
    project = get_project_or_404(session, project_id)
    project_access(session, project, user, Action.MANAGE_PROJECT)
    ensure_not_archived(project)
    values = {"username": username.strip().lower(), "role": role}
    new_user = session.scalars(select(User).where(User.username == values["username"])).first()
    error = None
    if role not in {r.value for r in Role}:
        error = "Pick a role from the list."
    elif new_user is None:
        error = "No user with that username. They need to sign up first."
    elif session.get(ProjectMember, (project.id, new_user.id)) is not None:
        error = f"{new_user.display_name} is already a member; change their role in the list."
    if error:
        return render_members(request, session, project, user, values=values, error=error, status_code=400)
    session.add(ProjectMember(project=project, user=new_user, role=role))
    session.commit()
    return redirect_to(f"/projects/{project.id}/members")


def get_member_or_404(session: Session, project: Project, user_id: int) -> ProjectMember:
    member = session.get(ProjectMember, (project.id, user_id))
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found")
    return member


@router.post("/projects/{project_id}/members/{user_id}/role")
def change_role(request: Request, session: SessionDep, user: CurrentUser, project_id: int, user_id: int, role: FormText = ""):
    project = get_project_or_404(session, project_id)
    project_access(session, project, user, Action.MANAGE_PROJECT)
    ensure_not_archived(project)
    member = get_member_or_404(session, project, user_id)
    error = None
    if role not in {r.value for r in Role}:
        error = "Pick a role from the list."
    elif member.role == Role.PM and role != Role.PM and pm_count(session, project) == 1:
        error = "A project needs at least one project manager. Make someone else project manager first."
    if error:
        return render_members(request, session, project, user, error=error, status_code=400)
    member.role = role
    session.commit()
    # A PM who made themselves analyst or QA can still see the project, but no longer manage it.
    return redirect_to(f"/projects/{project.id}/members")


@router.post("/projects/{project_id}/members/{user_id}/remove")
def remove_member(request: Request, session: SessionDep, user: CurrentUser, project_id: int, user_id: int):
    project = get_project_or_404(session, project_id)
    project_access(session, project, user, Action.MANAGE_PROJECT)
    ensure_not_archived(project)
    member = get_member_or_404(session, project, user_id)
    if member.role == Role.PM and pm_count(session, project) == 1:
        error = "A project needs at least one project manager. Make someone else project manager first."
        return render_members(request, session, project, user, error=error, status_code=400)
    session.delete(member)
    session.commit()
    return redirect_to("/projects" if user_id == user.id else f"/projects/{project.id}/members")
