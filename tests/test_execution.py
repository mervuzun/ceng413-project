"""Test runs, live status, sprint board, history and traceability (FR-18..24)."""

import re

from helpers import (
    add_member,
    add_step,
    add_to_sprint,
    link,
    new_case,
    new_epic,
    new_project,
    new_requirement,
    new_sprint,
    run,
    step_ids,
)


def setup_linked(client, steps=3):
    """A project with one requirement in a sprint, checked by one test case."""
    project = new_project(client)
    requirement = new_requirement(client, project, new_epic(client, project, "Login"), "User signs in")
    case = new_case(client, project, "Sign in with a valid password", steps=steps)
    link(client, case, requirement)
    sprint = new_sprint(client, project)
    add_to_sprint(client, sprint, requirement)
    return project, requirement, case, sprint


def board_count(client, sprint, status) -> int:
    """The number in a board column's heading, e.g. the 1 in 'failed 1'."""
    page = client.get(f"/sprints/{sprint}/board").text
    match = re.search(rf'status-{status}">{status}</span> <span class="count">(\d+)</span>', page)
    return int(match.group(1))


def test_all_steps_passed_verifies_the_requirement(client):
    _, requirement, case, sprint = setup_linked(client)
    assert run(client, case, ["passed", "passed", "passed"]).status_code == 303

    assert "status-passed" in client.get(f"/testcases/{case}").text
    page = client.get(f"/requirements/{requirement}").text
    assert 'User signs in <span class="badge status-verified">verified</span></h2>' in page
    assert board_count(client, sprint, "verified") == 1


def test_one_failed_step_fails_the_test_requirement_and_board(client):
    """The demo from the brief: run the test, fail one step, the board changes at once (FR-21, FR-22)."""
    _, requirement, case, sprint = setup_linked(client)
    assert board_count(client, sprint, "waiting") == 1

    run(client, case, ["passed", "failed", "passed"], actuals=["", "Error 500", ""])

    assert board_count(client, sprint, "waiting") == 0
    assert board_count(client, sprint, "failed") == 1
    page = client.get(f"/requirements/{requirement}").text
    assert 'User signs in <span class="badge status-failed">failed</span></h2>' in page
    assert "Error 500" in client.get(f"/testcases/{case}/runs").text


def test_steps_without_result_keep_the_requirement_waiting(client):
    _, requirement, case, sprint = setup_linked(client)
    run(client, case, ["passed", "", "passed"])
    assert "status-not_run" in client.get(f"/testcases/{case}").text
    assert board_count(client, sprint, "waiting") == 1


def test_latest_run_decides_and_history_keeps_every_run(client, browser):
    project, requirement, case, sprint = setup_linked(client)
    mehmet = browser("mehmet", "Mehmet Kaya")
    add_member(client, project, "mehmet", "qa")
    run(client, case, ["passed", "failed", "passed"])
    run(mehmet, case, ["passed", "passed", "passed"])

    assert board_count(client, sprint, "verified") == 1  # the newer run passed
    history = client.get(f"/testcases/{case}/runs").text
    assert "Run 1" in history and "Run 2" in history
    assert history.index("Run 2") < history.index("Run 1")  # newest first
    assert "by Ayşe Demir" in history and "by Mehmet Kaya" in history


def test_a_run_is_saved_under_the_signed_in_user(client):
    """Who ran a test comes from the login; a name sent in the form is ignored."""
    _, _, case, _ = setup_linked(client, steps=1)
    ids = [str(i) for i in step_ids(case)]
    data = {"executed_by": "Someone else", "step_id": ids, "outcome": ["passed"], "actual": [""]}
    assert client.post(f"/testcases/{case}/runs", data=data, follow_redirects=False).status_code == 303

    history = client.get(f"/testcases/{case}/runs").text
    assert "by Ayşe Demir" in history and "Someone else" not in history


def test_history_keeps_the_step_text_of_the_run(client):
    _, _, case, _ = setup_linked(client, steps=1)
    run(client, case, ["passed"])
    client.post(f"/steps/{step_ids(case)[0]}/edit", data={"action": "Changed action", "expected": "x"})

    history = client.get(f"/testcases/{case}/runs").text
    assert "Action 1" in history  # the run still shows what was tested then
    assert "Changed action" not in history


def test_deleted_step_keeps_history_and_new_step_starts_empty(client):
    """A new step must not inherit the result of a deleted step (even if it gets the same id)."""
    project, _, case, _ = setup_linked(client, steps=1)
    run(client, case, ["failed"], actuals=["Old failure"])
    client.post(f"/steps/{step_ids(case)[0]}/delete")
    add_step(client, case, "New action", "New expected")

    trace = client.get(f"/projects/{project}/trace").text
    assert "1. New action" in trace and "Old failure" not in trace
    history = client.get(f"/testcases/{case}/runs").text
    assert "Action 1" in history and "Old failure" in history  # the old run is unchanged


def test_run_history_card_without_runs(client):
    _, _, case, _ = setup_linked(client, steps=1)
    page = client.get(f"/testcases/{case}").text
    assert "Not run yet. Runs show up here." in page
    assert f'class="button secondary" href="/testcases/{case}/runs">Run history (0)</a>' in page


def test_run_history_card_shows_the_last_three_runs_newest_first(client):
    _, _, case, _ = setup_linked(client, steps=1)
    for outcome in ("failed", "passed", "failed", "passed"):
        run(client, case, [outcome])

    page = client.get(f"/testcases/{case}").text
    assert "Not run yet" not in page
    assert 'Run 4 <span class="badge role">latest</span>' in page
    assert "Run 3" in page and "Run 2" in page and "Run 1" not in page  # only the last three
    assert page.index("Run 4") < page.index("Run 3") < page.index("Run 2")
    assert page.count('<span class="badge role">latest</span>') == 1


def test_run_history_links_go_to_the_history_page(client):
    _, _, case, _ = setup_linked(client, steps=1)
    run(client, case, ["passed"])
    page = client.get(f"/testcases/{case}").text
    assert f'class="button secondary" href="/testcases/{case}/runs">Run history (1)</a>' in page
    assert f'<a href="/testcases/{case}/runs">View all runs</a>' in page
    assert "Run 1" in client.get(f"/testcases/{case}/runs").text


def test_a_member_who_cannot_run_tests_sees_the_run_history(client, browser):
    project, _, case, _ = setup_linked(client, steps=1)
    run(client, case, ["failed"])
    analyst = browser("bora", "Bora Analyst")
    add_member(client, project, "bora", "analyst")

    page = analyst.get(f"/testcases/{case}").text
    assert f'href="/testcases/{case}/runs">Run history (1)</a>' in page
    assert 'Run 1 <span class="badge role">latest</span>' in page
    assert analyst.get(f"/testcases/{case}/runs").status_code == 200


def test_requirement_page_lists_tests_with_latest_result(client, browser):
    """FR-08: two linked tests, one passed and one failed, so the requirement failed."""
    project, requirement, case, _ = setup_linked(client, steps=1)
    second = new_case(client, project, "Sign in with a wrong password", steps=1)
    link(client, second, requirement)
    can = browser("can", "Can Öz")
    add_member(client, project, "can", "qa")
    run(client, case, ["passed"])
    run(can, second, ["failed"])

    page = client.get(f"/requirements/{requirement}").text
    assert f"TC-{case}" in page and f"TC-{second}" in page
    assert "by Ayşe Demir" in page and "by Can Öz" in page
    assert "badge status-failed" in page


def test_deleting_a_test_case_recomputes_requirement_and_board(client):
    """Status is not stored: after a delete the next page load uses only the tests left."""
    project, requirement, case, sprint = setup_linked(client, steps=1)
    second = new_case(client, project, "Sign in with a wrong password", steps=1)
    link(client, second, requirement)
    run(client, case, ["passed"])
    run(client, second, ["failed"])
    assert board_count(client, sprint, "failed") == 1

    client.post(f"/testcases/{second}/delete")  # the failed test goes, the passed one is left
    page = client.get(f"/requirements/{requirement}").text
    assert 'User signs in <span class="badge status-verified">verified</span></h2>' in page
    assert board_count(client, sprint, "failed") == 0 and board_count(client, sprint, "verified") == 1

    client.post(f"/testcases/{case}/delete")  # no tests left: waiting for tests again
    page = client.get(f"/requirements/{requirement}").text
    assert 'User signs in <span class="badge status-waiting">waiting</span></h2>' in page
    assert board_count(client, sprint, "waiting") == 1


def test_filter_requirements_by_status(client):
    project, requirement, case, _ = setup_linked(client, steps=1)
    new_requirement(client, project, new_epic(client, project, "Reports"), "Export a report")
    run(client, case, ["passed"])

    verified = client.get(f"/projects/{project}/requirements?status=verified").text
    assert "User signs in" in verified and "Export a report" not in verified
    waiting = client.get(f"/projects/{project}/requirements?status=waiting").text
    assert "Export a report" in waiting and "User signs in" not in waiting


def test_run_form_checks_its_input(client):
    _, _, case, _ = setup_linked(client, steps=2)
    ids = [str(i) for i in step_ids(case)]

    response = run(client, case, ["", ""])
    assert response.status_code == 400 and "at least one step" in response.text
    response = run(client, case, ["passed", "maybe"])
    assert response.status_code == 400 and "passed, failed or not run" in response.text

    data = {"step_id": [ids[0]], "outcome": ["passed"], "actual": [""]}
    response = client.post(f"/testcases/{case}/runs", data=data)
    assert response.status_code == 400 and "steps changed" in response.text
    assert "status-not_run" in client.get(f"/testcases/{case}").text  # nothing was saved


def test_a_case_without_steps_cannot_run(client):
    case = new_case(client, new_project(client), steps=0)
    assert "no steps yet" in client.get(f"/testcases/{case}/run").text
    response = client.post(f"/testcases/{case}/runs")
    assert response.status_code == 400


def test_archived_project_cannot_run_tests(client):
    project, _, case, _ = setup_linked(client, steps=1)
    client.post(f"/projects/{project}/archive")
    assert run(client, case, ["passed"]).status_code == 409


def test_traceability_from_epic_to_step_result(client):
    """FR-24: epic -> requirement -> test case -> step -> result in one view."""
    project, requirement, case, _ = setup_linked(client, steps=2)
    unlinked = new_case(client, project, "Orphan test", steps=1)
    run(client, case, ["passed", "failed"], actuals=["", "Spinner never stops"])

    page = client.get(f"/projects/{project}/trace").text
    chain = ["Login", f"REQ-{requirement}", f"TC-{case}", "1. Action 1", "2. Action 2", "Spinner never stops"]
    positions = [page.index(text) for text in chain]
    assert positions == sorted(positions)  # shown in this order, top to bottom
    assert "Test cases not linked to any requirement" in page and f"TC-{unlinked}" in page
