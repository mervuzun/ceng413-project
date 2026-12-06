"""Derived status rules from the term project brief ("The core logic" slide).

A test case's status comes from its step results, and a requirement's status comes
from the statuses of its linked test cases. Nothing here touches the database, so
each rule is a plain unit test (tests/test_status.py).

Two cases the slide leaves open, decided here:
- A failed test outweighs tests that have not run: the requirement is FAILED.
- A requirement with no linked tests yet is WAITING (waiting for tests).
"""

from collections.abc import Iterable, Sequence
from enum import StrEnum


class StepOutcome(StrEnum):
    PASSED = "passed"
    FAILED = "failed"


class CaseStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    NOT_RUN = "not_run"


class RequirementStatus(StrEnum):
    VERIFIED = "verified"
    FAILED = "failed"
    WAITING = "waiting"


def case_status(step_outcomes: Sequence[StepOutcome | None]) -> CaseStatus:
    """Status of one test case run.

    step_outcomes has one entry per step of the test case; None means that step
    has no result yet.
    """
    if any(outcome == StepOutcome.FAILED for outcome in step_outcomes):
        return CaseStatus.FAILED
    if step_outcomes and all(outcome == StepOutcome.PASSED for outcome in step_outcomes):
        return CaseStatus.PASSED
    return CaseStatus.NOT_RUN


def requirement_status(case_statuses: Iterable[CaseStatus]) -> RequirementStatus:
    """Status of a requirement from the statuses of all its linked test cases."""
    statuses = list(case_statuses)
    if any(status == CaseStatus.FAILED for status in statuses):
        return RequirementStatus.FAILED
    if statuses and all(status == CaseStatus.PASSED for status in statuses):
        return RequirementStatus.VERIFIED
    return RequirementStatus.WAITING
