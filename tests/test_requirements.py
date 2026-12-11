"""Requirements (FR-05..08) through the real HTTP routes."""

from helpers import new_epic, new_project, new_requirement


def test_create_requirement_under_an_epic(client):
    project = new_project(client)
    epic = new_epic(client, project, "Login")
    requirement = new_requirement(client, project, epic, "User signs in", "Dashboard opens after a valid password")

    page = client.get(f"/requirements/{requirement}").text
    assert f"REQ-{requirement}: User signs in" in page
    assert "Dashboard opens after a valid password" in page
    assert "Epic: Login" in page
    assert "status-waiting" in page  # no tests linked yet
    assert "User signs in" in client.get(f"/projects/{project}/requirements").text


def test_title_and_acceptance_criteria_are_required(client):
    project = new_project(client)
    epic = new_epic(client, project)
    url = f"/projects/{project}/requirements"

    response = client.post(url, data={"epic_id": str(epic), "title": "", "acceptance_criteria": "x"})
    assert response.status_code == 400 and "Title is required." in response.text
    response = client.post(url, data={"epic_id": str(epic), "title": "Sign in", "acceptance_criteria": "  "})
    assert response.status_code == 400 and "Acceptance criteria is required." in response.text


def test_epic_must_belong_to_the_same_project(client):
    project = new_project(client, "A")
    new_epic(client, project, "Login")
    other_epic = new_epic(client, new_project(client, "B"))
    response = client.post(
        f"/projects/{project}/requirements",
        data={"epic_id": str(other_epic), "title": "Sign in", "acceptance_criteria": "x"},
    )
    assert response.status_code == 400
    assert "Pick an epic of this project." in response.text


def test_without_epics_the_page_asks_for_one_first(client):
    project = new_project(client)
    assert "Add an epic on the" in client.get(f"/projects/{project}/requirements").text
    response = client.post(f"/projects/{project}/requirements", data={"title": "x", "acceptance_criteria": "x"})
    assert response.status_code == 400 and "Pick an epic of this project." in response.text


def test_edit_requirement_and_move_it_to_another_epic(client):
    project = new_project(client)
    login = new_epic(client, project, "Login")
    reports = new_epic(client, project, "Reports")
    requirement = new_requirement(client, project, login)

    response = client.post(
        f"/requirements/{requirement}/edit",
        data={"epic_id": str(reports), "title": "Sign in", "acceptance_criteria": "Updated criteria"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    page = client.get(f"/requirements/{requirement}").text
    assert "Sign in" in page and "Updated criteria" in page and "Epic: Reports" in page


def test_edit_keeps_the_rules(client):
    project = new_project(client)
    requirement = new_requirement(client, project, new_epic(client, project))
    response = client.post(
        f"/requirements/{requirement}/edit", data={"epic_id": "999", "title": "x", "acceptance_criteria": "x"}
    )
    assert response.status_code == 400


def test_filter_by_epic(client):
    project = new_project(client)
    login = new_epic(client, project, "Login")
    reports = new_epic(client, project, "Reports")
    new_requirement(client, project, login, "Sign in with password")
    new_requirement(client, project, reports, "Export a PDF report")

    page = client.get(f"/projects/{project}/requirements?epic={login}").text
    assert "Sign in with password" in page
    assert "Export a PDF report" not in page


def test_archived_project_is_read_only(client):
    project = new_project(client)
    epic = new_epic(client, project)
    requirement = new_requirement(client, project, epic)
    client.post(f"/projects/{project}/archive")

    response = client.post(
        f"/projects/{project}/requirements", data={"epic_id": str(epic), "title": "x", "acceptance_criteria": "x"}
    )
    assert response.status_code == 409
    assert client.get(f"/requirements/{requirement}/edit").status_code == 409


def test_unknown_requirement_is_404(client):
    response = client.get("/requirements/999")
    assert response.status_code == 404 and "Requirement not found" in response.text
