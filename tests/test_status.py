"""The derived status rules from the brief, one case per rule."""

import pytest

from app.status import CaseStatus, RequirementStatus, StepOutcome, case_status, requirement_status

P, F = StepOutcome.PASSED, StepOutcome.FAILED


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        ([P, P, P], CaseStatus.PASSED),  # all steps passed -> the test passed
        ([P, F, P], CaseStatus.FAILED),  # any step failed -> the test failed
        ([F, None, None], CaseStatus.FAILED),  # a failure decides even before the run ends
        ([P, None, P], CaseStatus.NOT_RUN),  # a step without result -> not finished
        ([None, None], CaseStatus.NOT_RUN),
        ([], CaseStatus.NOT_RUN),  # a test with no steps cannot pass
    ],
)
def test_case_status(steps, expected):
    assert case_status(steps) == expected


@pytest.mark.parametrize(
    ("cases", "expected"),
    [
        ([CaseStatus.PASSED, CaseStatus.PASSED], RequirementStatus.VERIFIED),  # all tests passed
        ([CaseStatus.PASSED, CaseStatus.FAILED], RequirementStatus.FAILED),  # any test failed
        ([CaseStatus.PASSED, CaseStatus.NOT_RUN], RequirementStatus.WAITING),  # some not run yet
        ([CaseStatus.FAILED, CaseStatus.NOT_RUN], RequirementStatus.FAILED),  # failure outweighs waiting
        ([], RequirementStatus.WAITING),  # no linked tests yet
    ],
)
def test_requirement_status(cases, expected):
    assert requirement_status(cases) == expected


def test_requirement_status_accepts_a_generator():
    assert requirement_status(s for s in [CaseStatus.PASSED]) == RequirementStatus.VERIFIED
