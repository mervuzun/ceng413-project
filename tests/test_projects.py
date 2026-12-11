"""Projects and epics (FR-01..04) through the real HTTP routes."""

import re


def create_project(client, name="Library app", description="Course demo"):
    response = client.post("/projects", data={"name": name, "description": description}, follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"]  # /projects/<id>


def test_create_project_and_see_it_listed(client):
    url = create_project(client)
    assert re.fullmatch(r"/projects/\d+", url)
    assert "Library app" in client.get(url).text
    assert "Library app" in client.get("/projects").text


def test_project_name_is_required(client):
    response = client.post("/projects", data={"name": "   "})
    assert response.status_code == 400
    assert "Name is required." in response.text


def test_project_name_length_is_limited(client):
    response = client.post("/projects", data={"name": "x" * 201})
    assert response.status_code == 400


def test_edit_project(client):
    url = create_project(client)
    response = client.post(f"{url}/edit", data={"name": "Renamed", "description": ""}, follow_redirects=False)
    assert response.status_code == 303
    assert "Renamed" in client.get(url).text


def test_archive_hides_project_and_makes_it_read_only(client):
    url = create_project(client)
    client.post(f"{url}/archive")

    assert "Library app" not in client.get("/projects").text
    assert "Library app" in client.get("/projects?archived=true").text
    assert client.post(f"{url}/epics", data={"title": "Login"}).status_code == 409
    assert client.get(f"{url}/edit").status_code == 409

    client.post(f"{url}/archive")  # restore
    assert "Library app" in client.get("/projects").text


def test_epics_are_listed_by_priority(client):
    url = create_project(client)
    for title, priority in [("Reports", "low"), ("Login", "critical"), ("Search", "high")]:
        response = client.post(f"{url}/epics", data={"title": title, "priority": priority}, follow_redirects=False)
        assert response.status_code == 303

    page = client.get(url).text
    assert page.index("Login") < page.index("Search") < page.index("Reports")


def test_epic_priority_must_be_from_the_list(client):
    url = create_project(client)
    response = client.post(f"{url}/epics", data={"title": "Login", "priority": "urgent"})
    assert response.status_code == 400
    assert "Pick a priority" in response.text


def test_edit_epic(client):
    url = create_project(client)
    client.post(f"{url}/epics", data={"title": "Login", "priority": "low"})
    epic_link = re.search(r'href="(/epics/\d+/edit)"', client.get(url).text).group(1)

    response = client.post(epic_link, data={"title": "Sign in", "priority": "high"}, follow_redirects=False)
    assert response.status_code == 303
    page = client.get(url).text
    assert "Sign in" in page and 'badge high' in page


def test_unknown_project_is_404(client):
    response = client.get("/projects/999")
    assert response.status_code == 404
    assert "Project not found" in response.text


def test_user_input_is_escaped(client):
    url = create_project(client, name="<script>alert(1)</script>")
    page = client.get(url).text
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
