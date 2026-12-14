"""Create test data through the real HTTP routes, so tests read like the demo.

Each helper posts the same form a user would and returns the new row's id. Where a
route does not say the new id (adding an epic redirects to the project page), the
helper looks it up in the test database.
"""

import re

from sqlalchemy import select

from app.db import SessionLocal
from app.projects.models import Epic
from app.testcases.models import TestStep


# Meets the sign-up rule: 8+ characters, no spaces, lower and upper case, a digit.
PASSWORD = "Correct-Horse-7"
QUESTION = "first_pet"
ANSWER = "Pamuk"


def signup_form(username, display_name, password=PASSWORD, **changes):
    """The sign-up form's fields, filled in correctly; `changes` replaces any of them."""
    data = {
        "username": username,
        "display_name": display_name,
        "email": f"{username.lower()}@example.com",
        "password": password,
        "confirm": password,
        "question": QUESTION,
        "answer": ANSWER,
    }
    return data | changes


def register(client, username, display_name, password=PASSWORD, **changes):
    """Sign up through the form; the browser is then signed in as the new user."""
    response = client.post("/register", data=signup_form(username, display_name, password, **changes), follow_redirects=False)
    assert response.status_code == 303, response.text


def add_member(client, project_id, username, role):
    """The project manager (signed in on `client`) adds a user with a role: pm, analyst or qa."""
    data = {"username": username, "role": role}
    response = client.post(f"/projects/{project_id}/members", data=data, follow_redirects=False)
    assert response.status_code == 303, response.text


def new_id(response) -> int:
    """The id at the end of a 303 redirect such as /requirements/7."""
    assert response.status_code == 303, response.text
    return int(re.search(r"/(\d+)$", response.headers["location"]).group(1))


def new_project(client, name="Library app") -> int:
    return new_id(client.post("/projects", data={"name": name}, follow_redirects=False))


def new_epic(client, project_id, title="Login", priority="high") -> int:
    response = client.post(
        f"/projects/{project_id}/epics", data={"title": title, "priority": priority}, follow_redirects=False
    )
    assert response.status_code == 303, response.text
    with SessionLocal() as session:
        return session.scalars(select(Epic.id).where(Epic.project_id == project_id).order_by(Epic.id.desc())).first()


def new_requirement(client, project_id, epic_id, title="User signs in", criteria="A valid password opens the dashboard") -> int:
    data = {"epic_id": str(epic_id), "title": title, "acceptance_criteria": criteria}
    return new_id(client.post(f"/projects/{project_id}/requirements", data=data, follow_redirects=False))


def new_case(client, project_id, title="Sign in with a valid password", steps=2) -> int:
    """A test case with `steps` numbered steps."""
    case_id = new_id(client.post(f"/projects/{project_id}/testcases", data={"title": title}, follow_redirects=False))
    for number in range(1, steps + 1):
        add_step(client, case_id, f"Action {number}", f"Expected {number}")
    return case_id


def add_step(client, case_id, action, expected):
    response = client.post(
        f"/testcases/{case_id}/steps", data={"action": action, "expected": expected}, follow_redirects=False
    )
    assert response.status_code == 303, response.text


def link(client, case_id, requirement_id):
    response = client.post(
        f"/testcases/{case_id}/requirements", data={"requirement_id": str(requirement_id)}, follow_redirects=False
    )
    assert response.status_code == 303, response.text


def new_sprint(client, project_id, name="Sprint 1", start="2026-12-14", end="2026-12-25") -> int:
    data = {"name": name, "start_date": start, "end_date": end}
    return new_id(client.post(f"/projects/{project_id}/sprints", data=data, follow_redirects=False))


def add_to_sprint(client, sprint_id, requirement_id):
    response = client.post(
        f"/sprints/{sprint_id}/requirements", data={"requirement_id": str(requirement_id)}, follow_redirects=False
    )
    assert response.status_code == 303, response.text


def step_ids(case_id) -> list[int]:
    """The case's step ids in step order."""
    with SessionLocal() as session:
        query = select(TestStep.id).where(TestStep.test_case_id == case_id).order_by(TestStep.position)
        return list(session.scalars(query))


def run(client, case_id, outcomes, actuals=None):
    """Post a run as the user signed in on `client`.

    outcomes has one entry per step: "passed", "failed" or "" (not run).
    """
    ids = step_ids(case_id)
    data = {
        "step_id": [str(i) for i in ids],
        "outcome": list(outcomes),
        "actual": list(actuals or [""] * len(ids)),
    }
    return client.post(f"/testcases/{case_id}/runs", data=data, follow_redirects=False)
