"""Live status (FR-19..21): computed from stored run results on every request, never stored.

The rules themselves are the pure functions in app/status.py (unit-tested on their own).
This module only feeds them data from the database: the latest run of each test case.
Because nothing is cached, a new result shows on its requirement and sprint at once.
"""

from app.execution.models import StepResult, TestRun
from app.requirements.models import Requirement
from app.status import CaseStatus, RequirementStatus, StepOutcome, case_status, requirement_status
from app.testcases.models import TestCase


def step_outcome(result: StepResult) -> StepOutcome | None:
    """A stored outcome as the rules expect it; None means the step has no result."""
    return StepOutcome(result.outcome) if result.outcome else None


def latest_run(test_case: TestCase) -> TestRun | None:
    """Runs are ordered oldest first, so the last one is the latest (FR-23)."""
    return test_case.runs[-1] if test_case.runs else None


def run_status(run: TestRun) -> CaseStatus:
    """Status of one run: any failed step fails it, all passed passes it (FR-19)."""
    return case_status([step_outcome(result) for result in run.results])


def numbered_runs(test_case: TestCase) -> list[tuple[int, TestRun, CaseStatus]]:
    """Every run as (number, run, status), newest first; Run 1 is the oldest (FR-23)."""
    numbered = [(number, run, run_status(run)) for number, run in enumerate(test_case.runs, start=1)]
    return list(reversed(numbered))


def case_live_status(test_case: TestCase) -> CaseStatus:
    """A test case's status comes from its latest run; never run means not run."""
    run = latest_run(test_case)
    return run_status(run) if run else CaseStatus.NOT_RUN


def requirement_live_status(requirement: Requirement) -> RequirementStatus:
    """A requirement's status comes from all its linked test cases (FR-20)."""
    return requirement_status(case_live_status(case) for case in requirement.test_cases)
