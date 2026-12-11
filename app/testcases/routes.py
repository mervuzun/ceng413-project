"""Test case screens (FR-09..13): create and edit, link to requirements, ordered steps, copy.

Steps keep their order in `position` (1, 2, 3, ...). Adding appends, deleting renumbers,
moving swaps a step with its neighbour, so the numbers never have gaps.
"""

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy.orm import Session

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
from app.db import TITLE_MAX
from app.execution.live_status import case_live_status, latest_run, requirement_live_status
from app.projects.models import Project
from app.requirements.models import requirements_of_project
from app.testcases.models import TestCase, TestStep, cases_of_project
from app.web import templates

router = APIRouter()


def get_case_or_404(session: Session, case_id: int) -> TestCase:
    return get_or_404(session, TestCase, case_id, "Test case")


def get_step_or_404(session: Session, step_id: int) -> TestStep:
    return get_or_404(session, TestStep, step_id, "Step")


def renumber(case: TestCase) -> None:
    """Give the steps positions 1..n in their current order."""
    for position, step in enumerate(case.steps, start=1):
        step.position = position


# --- Test cases ---------------------------------------------------------------


def render_list(
    request: Request,
    session: Session,
    project: Project,
    *,
    values: dict | None = None,
    error: str | None = None,
    status_code: int = 200,
):
    rows = [(case, case_live_status(case)) for case in cases_of_project(session, project.id)]
    context = {"project": project, "rows": rows, "values": values or {}, "error": error}
    return templates.TemplateResponse(request, "testcases/list.html", context, status_code=status_code)


@router.get("/projects/{project_id}/testcases")
def list_cases(request: Request, session: SessionDep, project_id: int):
    project = get_project_or_404(session, project_id)
    return render_list(request, session, project)


@router.post("/projects/{project_id}/testcases")
def create_case(request: Request, session: SessionDep, project_id: int, title: FormText = "", preconditions: FormText = ""):
    """FR-09: a QA analyst creates a test case."""
    project = get_project_or_404(session, project_id)
    ensure_not_archived(project)
    values = {"title": title.strip(), "preconditions": preconditions.strip()}
    error = validate_title(values["title"], "Title")
    if error:
        return render_list(request, session, project, values=values, error=error, status_code=400)
    case = TestCase(project=project, **values)
    session.add(case)
    session.commit()
    return redirect_to(f"/testcases/{case.id}")


def render_case(
    request: Request,
    session: Session,
    case: TestCase,
    *,
    errors: dict | None = None,
    values: dict | None = None,
    status_code: int = 200,
):
    """The test case page: linked requirements, steps, and forms to change both."""
    linked_ids = {requirement.id for requirement in case.requirements}
    linkable = [r for r in requirements_of_project(session, case.project_id) if r.id not in linked_ids]
    context = {
        "project": case.project,
        "case": case,
        "status": case_live_status(case),
        "run": latest_run(case),
        "linked": [(requirement, requirement_live_status(requirement)) for requirement in case.requirements],
        "linkable": linkable,
        "errors": errors or {},
        "values": values or {},
    }
    return templates.TemplateResponse(request, "testcases/detail.html", context, status_code=status_code)


@router.get("/testcases/{case_id}")
def case_detail(request: Request, session: SessionDep, case_id: int):
    return render_case(request, session, get_case_or_404(session, case_id))


@router.get("/testcases/{case_id}/edit")
def edit_case_form(request: Request, session: SessionDep, case_id: int):
    case = get_case_or_404(session, case_id)
    ensure_not_archived(case.project)
    values = {"title": case.title, "preconditions": case.preconditions}
    return templates.TemplateResponse(
        request, "testcases/form.html", {"case": case, "values": values, "error": None}
    )


@router.post("/testcases/{case_id}/edit")
def update_case(request: Request, session: SessionDep, case_id: int, title: FormText = "", preconditions: FormText = ""):
    """FR-09: edit the title and preconditions."""
    case = get_case_or_404(session, case_id)
    ensure_not_archived(case.project)
    values = {"title": title.strip(), "preconditions": preconditions.strip()}
    error = validate_title(values["title"], "Title")
    if error:
        return templates.TemplateResponse(
            request, "testcases/form.html", {"case": case, "values": values, "error": error}, status_code=400
        )
    case.title = values["title"]
    case.preconditions = values["preconditions"]
    session.commit()
    return redirect_to(f"/testcases/{case.id}")


@router.post("/testcases/{case_id}/copy")
def copy_case(session: SessionDep, case_id: int):
    """FR-13: a new test case with the same preconditions, steps and requirement links.

    Runs are not copied: the copy has never been run, so its status starts as not run.
    """
    case = get_case_or_404(session, case_id)
    ensure_not_archived(case.project)
    copy = TestCase(
        project=case.project,
        title=f"Copy of {case.title}"[:TITLE_MAX],
        preconditions=case.preconditions,
        requirements=list(case.requirements),
        steps=[TestStep(position=step.position, action=step.action, expected=step.expected) for step in case.steps],
    )
    session.add(copy)
    session.commit()
    return redirect_to(f"/testcases/{copy.id}")


# --- Links to requirements --------------------------------------------------------


@router.post("/testcases/{case_id}/requirements")
def link_requirement(request: Request, session: SessionDep, case_id: int, requirement_id: FormText = ""):
    """FR-10: link the test case to a requirement of the same project."""
    case = get_case_or_404(session, case_id)
    ensure_not_archived(case.project)
    requirement = next(
        (r for r in requirements_of_project(session, case.project_id) if str(r.id) == requirement_id.strip()),
        None,
    )
    if requirement is None:
        return render_case(
            request, session, case, errors={"link": "Pick a requirement of this project."}, status_code=400
        )
    if requirement not in case.requirements:
        case.requirements.append(requirement)
        session.commit()
    return redirect_to(f"/testcases/{case.id}")


@router.post("/testcases/{case_id}/requirements/{requirement_id}/remove")
def unlink_requirement(session: SessionDep, case_id: int, requirement_id: int):
    """FR-10: remove a link. The requirement and the test case both stay."""
    case = get_case_or_404(session, case_id)
    ensure_not_archived(case.project)
    case.requirements = [r for r in case.requirements if r.id != requirement_id]
    session.commit()
    return redirect_to(f"/testcases/{case.id}")


# --- Steps --------------------------------------------------------------------------


def step_values(action: str, expected: str) -> tuple[dict, str | None]:
    values = {"action": action.strip(), "expected": expected.strip()}
    error = validate_required(values["action"], "Action") or validate_required(values["expected"], "Expected result")
    return values, error


@router.post("/testcases/{case_id}/steps")
def add_step(request: Request, session: SessionDep, case_id: int, action: FormText = "", expected: FormText = ""):
    """FR-11: append a step with an action and its expected result."""
    case = get_case_or_404(session, case_id)
    ensure_not_archived(case.project)
    values, error = step_values(action, expected)
    if error:
        return render_case(request, session, case, errors={"step": error}, values=values, status_code=400)
    case.steps.append(TestStep(position=len(case.steps) + 1, **values))
    session.commit()
    return redirect_to(f"/testcases/{case.id}")


@router.get("/steps/{step_id}/edit")
def edit_step_form(request: Request, session: SessionDep, step_id: int):
    step = get_step_or_404(session, step_id)
    ensure_not_archived(step.test_case.project)
    values = {"action": step.action, "expected": step.expected}
    return templates.TemplateResponse(
        request, "testcases/step_form.html", {"step": step, "values": values, "error": None}
    )


@router.post("/steps/{step_id}/edit")
def update_step(request: Request, session: SessionDep, step_id: int, action: FormText = "", expected: FormText = ""):
    """FR-12: edit a step. Past runs keep their own copy of the old text."""
    step = get_step_or_404(session, step_id)
    ensure_not_archived(step.test_case.project)
    values, error = step_values(action, expected)
    if error:
        return templates.TemplateResponse(
            request, "testcases/step_form.html", {"step": step, "values": values, "error": error}, status_code=400
        )
    step.action = values["action"]
    step.expected = values["expected"]
    session.commit()
    return redirect_to(f"/testcases/{step.test_case_id}")


@router.post("/steps/{step_id}/delete")
def delete_step(session: SessionDep, step_id: int):
    """FR-12: delete a step and close the gap in the numbering."""
    step = get_step_or_404(session, step_id)
    case = step.test_case
    ensure_not_archived(case.project)
    case.steps.remove(step)  # delete-orphan: removing it from the list deletes the row
    renumber(case)
    session.commit()
    return redirect_to(f"/testcases/{case.id}")


@router.post("/steps/{step_id}/move")
def move_step(session: SessionDep, step_id: int, direction: FormText = ""):
    """FR-12: swap a step with the one above ("up") or below ("down")."""
    if direction not in ("up", "down"):
        raise HTTPException(status_code=400, detail="Direction must be up or down")
    step = get_step_or_404(session, step_id)
    case = step.test_case
    ensure_not_archived(case.project)
    steps = case.steps
    index = steps.index(step)
    other = index - 1 if direction == "up" else index + 1
    if 0 <= other < len(steps):  # the first step cannot go up, the last cannot go down
        steps[index].position, steps[other].position = steps[other].position, steps[index].position
        session.commit()
    return redirect_to(f"/testcases/{case.id}")
