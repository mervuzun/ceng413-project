"""Sprints (FR-14..17) through the real HTTP routes."""

from helpers import add_to_sprint, new_epic, new_project, new_requirement, new_sprint


def test_create_and_edit_sprint(client):
    project = new_project(client)
    sprint = new_sprint(client, project, "Sprint 1", "2026-12-14", "2026-12-25")
    page = client.get(f"/sprints/{sprint}").text
    assert "Sprint 1" in page and "2026-12-14" in page and "status-planned" in page
    assert "Sprint 1" in client.get(f"/projects/{project}/sprints").text

    response = client.post(
        f"/sprints/{sprint}/edit",
        data={"name": "Sprint 1b", "goal": "Login works", "start_date": "2026-12-15", "end_date": "2026-12-26"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    page = client.get(f"/sprints/{sprint}").text
    assert "Sprint 1b" in page and "Login works" in page and "2026-12-26" in page


def test_sprint_dates_are_checked(client):
    project = new_project(client)
    url = f"/projects/{project}/sprints"
    response = client.post(url, data={"name": "S1", "start_date": "2026-12-20", "end_date": "2026-12-10"})
    assert response.status_code == 400 and "cannot be before the start date" in response.text
    response = client.post(url, data={"name": "S1", "start_date": "", "end_date": "2026-12-10"})
    assert response.status_code == 400 and "Start and end date are required" in response.text
    response = client.post(url, data={"name": "", "start_date": "2026-12-01", "end_date": "2026-12-10"})
    assert response.status_code == 400 and "Name is required." in response.text


def test_add_and_remove_requirements(client):
    project = new_project(client)
    epic = new_epic(client, project)
    sign_in = new_requirement(client, project, epic, "Sign in")
    sign_out = new_requirement(client, project, epic, "Sign out")
    sprint = new_sprint(client, project)

    add_to_sprint(client, sprint, sign_in)
    add_to_sprint(client, sprint, sign_out)
    add_to_sprint(client, sprint, sign_in)  # adding twice keeps it once
    page = client.get(f"/sprints/{sprint}").text
    assert page.count(f"/requirements/{sign_in}\"") == 1 and f"REQ-{sign_out}" in page
    assert "Sprint 1" in client.get(f"/requirements/{sign_in}").text  # the requirement shows its sprint

    client.post(f"/sprints/{sprint}/requirements/{sign_in}/remove")
    page = client.get(f"/sprints/{sprint}").text
    assert f"/requirements/{sign_in}\"" not in page and f"REQ-{sign_out}" in page
    assert "Sign in" in client.get(f"/requirements/{sign_in}").text  # the requirement itself stays


def test_cannot_add_a_requirement_of_another_project(client):
    other = new_project(client, "Other")
    foreign = new_requirement(client, other, new_epic(client, other))
    sprint = new_sprint(client, new_project(client, "Mine"))
    response = client.post(f"/sprints/{sprint}/requirements", data={"requirement_id": str(foreign)})
    assert response.status_code == 400 and "Pick a requirement of this project." in response.text


def test_states_move_forward_and_closed_is_read_only(client):
    project = new_project(client)
    requirement = new_requirement(client, project, new_epic(client, project))
    sprint = new_sprint(client, project)

    client.post(f"/sprints/{sprint}/advance")
    assert "status-active" in client.get(f"/sprints/{sprint}").text
    add_to_sprint(client, sprint, requirement)  # an active sprint can still change
    client.post(f"/sprints/{sprint}/advance")
    page = client.get(f"/sprints/{sprint}").text
    assert "status-closed" in page and "can no longer change" in page

    assert client.post(f"/sprints/{sprint}/advance").status_code == 409
    assert client.post(f"/sprints/{sprint}/requirements/{requirement}/remove").status_code == 409
    assert client.get(f"/sprints/{sprint}/edit").status_code == 409


def test_archived_project_sprints_are_read_only(client):
    project = new_project(client)
    sprint = new_sprint(client, project)
    client.post(f"/projects/{project}/archive")
    assert client.post(f"/sprints/{sprint}/advance").status_code == 409
    data = {"name": "S2", "start_date": "2026-12-01", "end_date": "2026-12-10"}
    assert client.post(f"/projects/{project}/sprints", data=data).status_code == 409


def test_unknown_sprint_is_404(client):
    assert client.get("/sprints/999").status_code == 404
    assert client.get("/sprints/999/board").status_code == 404
