"""Execution and live status screens (FR-18..24): run a test, history, sprint board, traceability.

No page here stores a status. Each one asks live_status.py, which works it out from the
stored step results, so a result entered a second ago already shows everywhere (FR-21).
"""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from sqlalchemy.orm import Session

from app.common import (
    FormText,
    SessionDep,
    ensure_not_archived,
    get_or_404,
    get_project_or_404,
    redirect_to,
    validate_title,
)
from app.execution.live_status import case_live_status, latest_run, requirement_live_status, run_status
from app.execution.models import StepResult, TestRun
from app.projects.models import Project
from app.sprints.models import Sprint
from app.status import RequirementStatus, StepOutcome, requirement_status
from app.testcases.models import TestCase, cases_of_project
from app.web import templates

router = APIRouter()

FormList = Annotated[list[str] | None, Form()]
ALLOWED_OUTCOMES = {""} | {outcome.value for outcome in StepOutcome}  # "" = no result for this step


def get_case_or_404(session: Session, case_id: int) -> TestCase:
    return get_or_404(session, TestCase, case_id, "Test case")


# --- Run a test case (FR-18) -------------------------------------------------------------


def render_run_form(
    request: Request, case: TestCase, *, values: dict | None = None, error: str | None = None, status_code: int = 200
):
    context = {"project": case.project, "case": case, "values": values or {}, "error": error}
    return templates.TemplateResponse(request, "execution/run_form.html", context, status_code=status_code)


def validate_run(case: TestCase, executed_by: str, step_ids: list[str], outcomes: list[str], actuals: list[str]) -> str | None:
    """The form sends three lists, one entry per step, in the same order."""
    if not case.steps:
        return "This test case has no steps yet. Add steps before running it."
    if not (len(step_ids) == len(outcomes) == len(actuals)):
        return "The form was incomplete. Open the run page again."
    if sorted(step_ids) != sorted(str(step.id) for step in case.steps):
        return "The steps changed while you were running the test. Open the run page again."
    if any(outcome not in ALLOWED_OUTCOMES for outcome in outcomes):
        return "A step result must be passed, failed or not run."
    if not any(outcomes):
        return "Record a result for at least one step."
    return validate_title(executed_by, "Run by")


@router.get("/testcases/{case_id}/run")
def run_form(request: Request, session: SessionDep, case_id: int):
    case = get_case_or_404(session, case_id)
    ensure_not_archived(case.project)
    return render_run_form(request, case)


@router.post("/testcases/{case_id}/runs")
def save_run(
    request: Request,
    session: SessionDep,
    case_id: int,
    executed_by: FormText = "",
    step_id: FormList = None,
    outcome: FormList = None,
    actual: FormList = None,
):
    """FR-18: store a run: passed or failed per step, an optional note of what really happened."""
    case = get_case_or_404(session, case_id)
    ensure_not_archived(case.project)
    executed_by = executed_by.strip()
    step_ids, outcomes, actuals = step_id or [], outcome or [], actual or []
    error = validate_run(case, executed_by, step_ids, outcomes, actuals)
    if error:
        values = {
            "executed_by": executed_by,
            "outcomes": dict(zip(step_ids, outcomes, strict=False)),
            "actuals": dict(zip(step_ids, actuals, strict=False)),
        }
        return render_run_form(request, case, values=values, error=error, status_code=400)

    steps_by_id = {str(step.id): step for step in case.steps}
    run = TestRun(test_case=case, executed_by=executed_by)
    for sid, result_outcome, result_actual in zip(step_ids, outcomes, actuals, strict=True):
        step = steps_by_id[sid]
        # Copy the step's text: history must not change when the step is edited later (FR-23).
        run.results.append(
            StepResult(
                step_id=step.id,
                position=step.position,
                action=step.action,
                expected=step.expected,
                outcome=result_outcome or None,
                actual=result_actual.strip(),
            )
        )
    session.add(run)
    session.commit()
    return redirect_to(f"/testcases/{case.id}/runs")


# --- History (FR-23) -----------------------------------------------------------------------


@router.get("/testcases/{case_id}/runs")
def run_history(request: Request, session: SessionDep, case_id: int):
    """Every run of a test case, newest first. The newest one decides the status."""
    case = get_case_or_404(session, case_id)
    numbered = [(number, run, run_status(run)) for number, run in enumerate(case.runs, start=1)]
    context = {
        "project": case.project,
        "case": case,
        "status": case_live_status(case),
        "runs": list(reversed(numbered)),
    }
    return templates.TemplateResponse(request, "execution/history.html", context)


# --- Sprint board (FR-22) ------------------------------------------------------------------

BOARD_COLUMNS = [RequirementStatus.WAITING, RequirementStatus.FAILED, RequirementStatus.VERIFIED]


@router.get("/sprints/{sprint_id}/board")
def sprint_board(request: Request, session: SessionDep, sprint_id: int):
    """The sprint's requirements in one column per live status, with counts."""
    sprint = get_or_404(session, Sprint, sprint_id, "Sprint")
    columns: dict[RequirementStatus, list] = {status: [] for status in BOARD_COLUMNS}
    for requirement in sprint.requirements:
        columns[requirement_live_status(requirement)].append(requirement)
    context = {
        "project": sprint.project,
        "sprint": sprint,
        "columns": list(columns.items()),
        "total": len(sprint.requirements),
        "verified": len(columns[RequirementStatus.VERIFIED]),
    }
    return templates.TemplateResponse(request, "execution/board.html", context)


# --- Traceability (FR-24) ------------------------------------------------------------------


def case_node(case: TestCase) -> dict:
    """A test case with each current step paired with its result in the latest run."""
    run = latest_run(case)
    result_by_step = {result.step_id: result for result in run.results} if run else {}
    return {
        "case": case,
        "status": case_live_status(case),
        "run": run,
        "steps": [(step, result_by_step.get(step.id)) for step in case.steps],
    }


def trace_tree(project: Project) -> list[dict]:
    """epic -> requirement -> test case -> step -> result, epics by priority."""
    tree = []
    for epic in project.epics_by_priority():
        requirements = []
        for requirement in epic.requirements:
            cases = [case_node(case) for case in requirement.test_cases]
            status = requirement_status(node["status"] for node in cases)
            requirements.append({"requirement": requirement, "status": status, "cases": cases})
        tree.append({"epic": epic, "requirements": requirements})
    return tree


@router.get("/projects/{project_id}/trace")
def traceability(request: Request, session: SessionDep, project_id: int):
    """One view from every epic down to the result of every step (FR-24).

    Test cases linked to no requirement are listed apart: they prove nothing yet.
    """
    project = get_project_or_404(session, project_id)
    unlinked = [case for case in cases_of_project(session, project.id) if not case.requirements]
    context = {"project": project, "tree": trace_tree(project), "unlinked": unlinked}
    return templates.TemplateResponse(request, "execution/trace.html", context)
