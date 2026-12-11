"""Test cases, steps and requirement links (FR-09..13) through the real HTTP routes."""

from helpers import add_step, link, new_case, new_epic, new_id, new_project, new_requirement, run, step_ids

ACTIONS = ("Open login", "Type password", "Press enter")


def steps_in_page(client, case_id) -> list[str]:
    """The step actions from ACTIONS that the page shows, in the order it shows them."""
    page = client.get(f"/testcases/{case_id}").text
    return sorted((action for action in ACTIONS if action in page), key=page.index)


def test_create_and_edit_test_case(client):
    project = new_project(client)
    case = new_id(
        client.post(
            f"/projects/{project}/testcases",
            data={"title": "Sign in", "preconditions": "A user exists"},
            follow_redirects=False,
        )
    )
    page = client.get(f"/testcases/{case}").text
    assert f"TC-{case}: Sign in" in page and "A user exists" in page

    response = client.post(f"/testcases/{case}/edit", data={"title": "Sign in again", "preconditions": ""}, follow_redirects=False)
    assert response.status_code == 303
    assert "Sign in again" in client.get(f"/testcases/{case}").text


def test_test_case_title_is_required(client):
    project = new_project(client)
    response = client.post(f"/projects/{project}/testcases", data={"title": " "})
    assert response.status_code == 400 and "Title is required." in response.text


def test_link_and_unlink_requirements(client):
    project = new_project(client)
    epic = new_epic(client, project)
    first = new_requirement(client, project, epic, "Sign in")
    second = new_requirement(client, project, epic, "Sign out")
    case = new_case(client, project)

    link(client, case, first)
    link(client, case, second)
    link(client, case, first)  # linking twice keeps one link
    page = client.get(f"/requirements/{first}").text
    assert f"TC-{case}" in page
    assert client.get(f"/projects/{project}/testcases").text.count(f"REQ-{first}") == 1

    client.post(f"/testcases/{case}/requirements/{first}/remove")
    assert f"TC-{case}" not in client.get(f"/requirements/{first}").text
    assert f"TC-{case}" in client.get(f"/requirements/{second}").text


def test_cannot_link_a_requirement_of_another_project(client):
    other = new_project(client, "Other")
    foreign = new_requirement(client, other, new_epic(client, other))
    case = new_case(client, new_project(client, "Mine"))
    response = client.post(f"/testcases/{case}/requirements", data={"requirement_id": str(foreign)})
    assert response.status_code == 400 and "Pick a requirement of this project." in response.text


def test_steps_keep_their_order(client):
    case = new_case(client, new_project(client), steps=0)
    for action in ACTIONS:
        add_step(client, case, action, "ok")
    assert steps_in_page(client, case) == list(ACTIONS)


def test_step_needs_action_and_expected_result(client):
    case = new_case(client, new_project(client), steps=0)
    response = client.post(f"/testcases/{case}/steps", data={"action": "Open login", "expected": ""})
    assert response.status_code == 400 and "Expected result is required." in response.text


def test_move_edit_and_delete_steps(client):
    case = new_case(client, new_project(client), steps=0)
    for action in ACTIONS:
        add_step(client, case, action, "ok")
    first, second, third = step_ids(case)

    client.post(f"/steps/{third}/move", data={"direction": "up"})
    assert steps_in_page(client, case) == ["Open login", "Press enter", "Type password"]
    client.post(f"/steps/{first}/move", data={"direction": "up"})  # already first: nothing changes
    assert steps_in_page(client, case) == ["Open login", "Press enter", "Type password"]

    client.post(f"/steps/{second}/edit", data={"action": "Type password", "expected": "Dots are shown"})
    assert "Dots are shown" in client.get(f"/testcases/{case}").text

    client.post(f"/steps/{first}/delete")
    assert steps_in_page(client, case) == ["Press enter", "Type password"]
    assert step_ids(case) == [third, second]  # renumbered 1, 2 without a gap


def test_move_needs_a_direction(client):
    case = new_case(client, new_project(client), steps=1)
    response = client.post(f"/steps/{step_ids(case)[0]}/move", data={"direction": "sideways"})
    assert response.status_code == 400


def test_copy_keeps_steps_and_links_but_not_runs(client):
    project = new_project(client)
    requirement = new_requirement(client, project, new_epic(client, project))
    case = new_case(client, project, "Sign in", steps=2)
    link(client, case, requirement)
    assert run(client, case, ["passed", "passed"]).status_code == 303

    copy = new_id(client.post(f"/testcases/{case}/copy", follow_redirects=False))
    assert copy != case
    page = client.get(f"/testcases/{copy}").text
    assert "Copy of Sign in" in page
    assert "Action 1" in page and "Action 2" in page
    assert f"REQ-{requirement}" in page
    assert "status-not_run" in page  # the copy has not run yet
    assert len(step_ids(copy)) == 2 and set(step_ids(copy)).isdisjoint(step_ids(case))


def test_archived_project_test_cases_are_read_only(client):
    project = new_project(client)
    case = new_case(client, project, steps=1)
    client.post(f"/projects/{project}/archive")
    assert client.post(f"/testcases/{case}/steps", data={"action": "a", "expected": "b"}).status_code == 409
    assert client.post(f"/testcases/{case}/copy").status_code == 409
    assert client.post(f"/steps/{step_ids(case)[0]}/delete").status_code == 409


def test_unknown_test_case_is_404(client):
    assert client.get("/testcases/999").status_code == 404
    assert client.get("/steps/999/edit").status_code == 404
