"""Roles per project (OPT-1). Every member sees the project; the role decides what they change.

    Project manager   everything
    Business analyst  requirements
    QA analyst        test cases, steps, links and runs
"""

import pytest
from sqlalchemy import select

from app.auth.models import User
from app.db import SessionLocal
from app.requirements.models import Requirement
from app.testcases.models import TestCase
from helpers import add_member, link, new_case, new_epic, new_project, new_requirement, new_sprint, run, step_ids


@pytest.fixture
def team(client, browser):
    """Ayşe (PM) runs a project with Bora (business analyst) and Cem (QA analyst)."""
    project = new_project(client)
    epic = new_epic(client, project, "Login")
    requirement = new_requirement(client, project, epic, "User signs in")
    case = new_case(client, project, "Sign in with a valid password", steps=2)
    link(client, case, requirement)
    bora, cem = browser("bora", "Bora Analyst"), browser("cem", "Cem Tester")
    add_member(client, project, "bora", "analyst")
    add_member(client, project, "cem", "qa")
    return {"pm": client, "analyst": bora, "qa": cem, "project": project, "epic": epic,
            "requirement": requirement, "case": case}


def post(client, url, data=None):
    return client.post(url, data=data or {}, follow_redirects=False)


def user_id(username: str) -> int:
    with SessionLocal() as session:
        return session.scalars(select(User.id).where(User.username == username)).one()


# --- The example from the brief ---------------------------------------------------------


def test_qa_analyst_cannot_delete_a_requirement(team):
    response = post(team["qa"], f"/requirements/{team['requirement']}/delete")
    assert response.status_code == 403
    assert "QA analyst" in response.text and "cannot change requirements" in response.text
    with SessionLocal() as session:
        assert session.get(Requirement, team["requirement"]) is not None


def test_business_analyst_deletes_a_requirement_and_the_test_case_stays(team):
    sprint = new_sprint(team["pm"], team["project"])
    post(team["pm"], f"/sprints/{sprint}/requirements", {"requirement_id": str(team["requirement"])})

    response = post(team["analyst"], f"/requirements/{team['requirement']}/delete")
    assert response.status_code == 303
    with SessionLocal() as session:
        assert session.get(Requirement, team["requirement"]) is None
        case = session.get(TestCase, team["case"])
        assert case is not None and case.requirements == []  # only the link went
    assert f"REQ-{team['requirement']}" not in team["pm"].get(f"/sprints/{sprint}").text  # out of the sprint too


# --- Requirements: analyst and PM ------------------------------------------------------------


def test_only_analyst_and_pm_change_requirements(team):
    url = f"/projects/{team['project']}/requirements"
    data = {"epic_id": str(team["epic"]), "title": "User signs out", "acceptance_criteria": "Session ends"}
    assert post(team["qa"], url, data).status_code == 403
    assert post(team["analyst"], url, data).status_code == 303

    edit = f"/requirements/{team['requirement']}/edit"
    assert team["qa"].get(edit).status_code == 403
    assert team["analyst"].get(edit).status_code == 200
    assert team["pm"].get(edit).status_code == 200


# --- Tests: QA and PM ------------------------------------------------------------------------


def test_only_qa_and_pm_change_test_cases(team):
    case = team["case"]
    analyst, qa = team["analyst"], team["qa"]
    assert post(analyst, f"/projects/{team['project']}/testcases", {"title": "New"}).status_code == 403
    assert post(analyst, f"/testcases/{case}/steps", {"action": "a", "expected": "b"}).status_code == 403
    assert post(analyst, f"/testcases/{case}/copy").status_code == 403
    assert post(analyst, f"/steps/{step_ids(case)[0]}/delete").status_code == 403
    assert post(analyst, f"/testcases/{case}/requirements/{team['requirement']}/remove").status_code == 403
    assert post(analyst, f"/testcases/{case}/delete").status_code == 403

    assert post(qa, f"/projects/{team['project']}/testcases", {"title": "New"}).status_code == 303
    assert post(qa, f"/testcases/{case}/steps", {"action": "a", "expected": "b"}).status_code == 303
    assert post(qa, f"/testcases/{case}/delete").status_code == 303


def test_only_qa_and_pm_run_tests(team):
    assert team["analyst"].get(f"/testcases/{team['case']}/run").status_code == 403
    assert run(team["analyst"], team["case"], ["passed", "passed"]).status_code == 403
    assert run(team["qa"], team["case"], ["passed", "passed"]).status_code == 303
    assert "by Cem Tester" in team["pm"].get(f"/testcases/{team['case']}/runs").text


# --- Project, epics, sprints, members: PM only ----------------------------------------------


@pytest.mark.parametrize("role", ["analyst", "qa"])
def test_only_the_project_manager_manages_the_project(team, role):
    user, project = team[role], team["project"]
    assert user.get(f"/projects/{project}/edit").status_code == 403
    assert post(user, f"/projects/{project}/edit", {"name": "Renamed"}).status_code == 403
    assert post(user, f"/projects/{project}/archive").status_code == 403
    assert post(user, f"/projects/{project}/epics", {"title": "E", "priority": "low"}).status_code == 403
    assert user.get(f"/epics/{team['epic']}/edit").status_code == 403
    data = {"name": "Sprint 1", "start_date": "2026-12-14", "end_date": "2026-12-25"}
    assert post(user, f"/projects/{project}/sprints", data).status_code == 403
    assert post(user, f"/projects/{project}/members", {"username": "ayse", "role": "qa"}).status_code == 403


def test_only_the_project_manager_changes_a_sprint(team):
    sprint = new_sprint(team["pm"], team["project"])
    data = {"requirement_id": str(team["requirement"])}
    assert post(team["qa"], f"/sprints/{sprint}/requirements", data).status_code == 403
    assert post(team["analyst"], f"/sprints/{sprint}/advance").status_code == 403
    assert post(team["pm"], f"/sprints/{sprint}/requirements", data).status_code == 303


# --- Seeing a project --------------------------------------------------------------------------


@pytest.mark.parametrize("role", ["analyst", "qa"])
def test_every_member_can_see_every_page(team, role):
    user, project = team[role], team["project"]
    sprint = new_sprint(team["pm"], project)
    pages = [
        f"/projects/{project}", f"/projects/{project}/requirements", f"/projects/{project}/testcases",
        f"/projects/{project}/sprints", f"/projects/{project}/trace", f"/projects/{project}/members",
        f"/requirements/{team['requirement']}", f"/testcases/{team['case']}", f"/testcases/{team['case']}/runs",
        f"/sprints/{sprint}", f"/sprints/{sprint}/board",
    ]
    for page in pages:
        assert user.get(page).status_code == 200, page


def test_someone_outside_the_project_sees_nothing(team, browser):
    outsider = browser("deniz", "Deniz Outsider")
    for page in (f"/projects/{team['project']}", f"/requirements/{team['requirement']}", f"/testcases/{team['case']}"):
        response = outsider.get(page)
        assert response.status_code == 403 and "not a member" in response.text, page
    assert "Library app" not in outsider.get("/projects").text


def test_pages_show_only_the_buttons_the_role_can_use(team):
    requirement_page = f"/requirements/{team['requirement']}"
    assert "/delete" not in team["qa"].get(requirement_page).text
    assert "/delete" in team["analyst"].get(requirement_page).text

    case_page = f"/testcases/{team['case']}"
    assert "Run this test" not in team["analyst"].get(case_page).text
    assert "Run this test" in team["qa"].get(case_page).text
    assert "Add epic" not in team["qa"].get(f"/projects/{team['project']}").text


# --- Members tab ----------------------------------------------------------------------------


def test_members_tab_lists_roles(team):
    page = team["qa"].get(f"/projects/{team['project']}/members").text
    assert "Ayşe Demir" in page and "Bora Analyst" in page and "Cem Tester" in page
    assert "Business analyst" in page and "QA analyst" in page and "Project manager" in page


def test_adding_a_member_checks_the_username_and_role(team):
    url = f"/projects/{team['project']}/members"
    pm = team["pm"]
    assert "No user with that username." in post(pm, url, {"username": "ghost", "role": "qa"}).text
    assert "already a member" in post(pm, url, {"username": "cem", "role": "qa"}).text
    assert "Pick a role" in post(pm, url, {"username": "cem", "role": "admin"}).text


def test_changing_a_role_changes_the_rights_at_once(team):
    project, qa = team["project"], team["qa"]
    cem_id = user_id("cem")
    assert post(team["pm"], f"/projects/{project}/members/{cem_id}/role", {"role": "analyst"}).status_code == 303
    assert post(qa, f"/requirements/{team['requirement']}/delete").status_code == 303  # now an analyst

    assert post(team["pm"], f"/projects/{project}/members/{cem_id}/remove").status_code == 303
    assert qa.get(f"/projects/{project}").status_code == 403  # no longer a member


def test_a_project_keeps_at_least_one_project_manager(team):
    project, pm = team["project"], team["pm"]
    ayse_id = user_id("ayse")
    response = post(pm, f"/projects/{project}/members/{ayse_id}/role", {"role": "qa"})
    assert response.status_code == 400 and "at least one project manager" in response.text
    response = post(pm, f"/projects/{project}/members/{ayse_id}/remove")
    assert response.status_code == 400 and "at least one project manager" in response.text


def test_creator_of_a_project_is_its_project_manager(client):
    project = new_project(client, "Fresh")
    page = client.get(f"/projects/{project}/members").text
    assert "Ayşe Demir" in page and "(you)" in page and 'value="pm" selected' in page
