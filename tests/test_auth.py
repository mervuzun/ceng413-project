"""Sign up, sign in, sign out, and how sessions and passwords are protected (OPT-1)."""

import hashlib
from datetime import timedelta

from sqlalchemy import select, update

from app.auth.models import LoginSession, User
from app.auth.security import hash_password, verify_password
from app.auth.sessions import COOKIE_NAME
from app.db import SessionLocal, utc_now
from helpers import PASSWORD, new_project, register


def sign_in(client, username, password=PASSWORD, next_page=None):
    data = {"username": username, "password": password}
    if next_page is not None:
        data["next"] = next_page
    return client.post("/login", data=data, follow_redirects=False)


# --- Pages need a signed-in user ----------------------------------------------------


def test_pages_send_a_visitor_to_the_sign_in_page(anonymous):
    response = anonymous.get("/projects", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/login?next=%2Fprojects"

    response = anonymous.get("/projects/1/requirements?status=failed", follow_redirects=False)
    assert response.headers["location"] == "/login?next=%2Fprojects%2F1%2Frequirements%3Fstatus%3Dfailed"

    response = anonymous.post("/projects", data={"name": "X"}, follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/login"


def test_health_checks_and_sign_in_pages_are_public(anonymous):
    for path in ("/healthz", "/readyz", "/login", "/register"):
        assert anonymous.get(path).status_code == 200, path


# --- Sign up --------------------------------------------------------------------------


def test_sign_up_signs_the_user_in(anonymous):
    register(anonymous, "Mehmet", "Mehmet Kaya")  # usernames are stored in lower case
    page = anonymous.get("/projects").text
    assert "Mehmet Kaya" in page and "@mehmet" in page


def test_sign_up_checks_its_input(anonymous):
    def sign_up(username="mehmet", name="Mehmet Kaya", password=PASSWORD, confirm=PASSWORD):
        data = {"username": username, "display_name": name, "password": password, "confirm": confirm}
        return anonymous.post("/register", data=data, follow_redirects=False)

    assert "Username: 3 to 32 characters" in sign_up(username="me").text
    assert "Username: 3 to 32 characters" in sign_up(username="mehmet kaya").text
    assert "Full name is required." in sign_up(name="  ").text
    assert "Password must be 8 to 128 characters." in sign_up(password="short", confirm="short").text
    assert "The two passwords do not match." in sign_up(confirm="something else").text
    assert sign_up().status_code == 303
    response = sign_up(username="MEHMET")
    assert response.status_code == 400 and "That username is taken." in response.text


# --- Sign in and out ------------------------------------------------------------------


def test_sign_in_with_the_right_password_only(client):
    client.post("/logout")
    wrong = sign_in(client, "ayse", "not the password")
    unknown = sign_in(client, "nobody", PASSWORD)
    # Same answer for both, so the page does not tell which usernames exist.
    assert wrong.status_code == unknown.status_code == 400
    assert "Wrong username or password." in wrong.text and "Wrong username or password." in unknown.text

    response = sign_in(client, "ayse", next_page="/projects?archived=true")
    assert response.status_code == 303 and response.headers["location"] == "/projects?archived=true"
    assert client.get("/projects", follow_redirects=False).status_code == 200


def test_sign_in_only_goes_back_to_pages_of_this_site(client):
    client.post("/logout")
    for target in ("//evil.example/x", "https://evil.example/x", "/\\evil.example"):
        response = sign_in(client, "ayse", next_page=target)
        assert response.headers["location"] == "/projects", target


def test_sign_out_ends_the_session_on_the_server(client):
    token = client.cookies[COOKIE_NAME]
    client.post("/logout")
    assert client.get("/projects", follow_redirects=False).status_code == 303

    client.cookies.set(COOKIE_NAME, token)  # a copied cookie no longer works either
    assert client.get("/projects", follow_redirects=False).status_code == 303


def test_signing_in_again_replaces_the_old_session(client):
    old = client.cookies[COOKIE_NAME]
    sign_in(client, "ayse")
    assert client.cookies[COOKIE_NAME] != old
    with SessionLocal() as session:
        assert len(session.scalars(select(LoginSession)).all()) == 1  # the old token is gone


def test_an_expired_session_needs_a_new_sign_in(client):
    with SessionLocal() as session:
        session.execute(update(LoginSession).values(expires_at=utc_now() - timedelta(minutes=1)))
        session.commit()
    assert client.get("/projects", follow_redirects=False).status_code == 303


# --- What is stored, and how the cookie is sent ----------------------------------------


def test_passwords_and_tokens_are_stored_only_as_hashes(client):
    token = client.cookies[COOKIE_NAME]
    with SessionLocal() as session:
        user = session.scalars(select(User).where(User.username == "ayse")).one()
        login = session.scalars(select(LoginSession)).one()
    assert user.password_hash.startswith("scrypt$") and PASSWORD not in user.password_hash
    assert login.token_hash == hashlib.sha256(token.encode()).hexdigest() and token not in login.token_hash


def test_password_hashes_are_salted_and_verified():
    first, second = hash_password("same password"), hash_password("same password")
    assert first != second  # a random salt per password
    assert verify_password("same password", first) and not verify_password("other", first)
    assert not verify_password("same password", "not a hash")


def test_session_cookie_flags(anonymous):
    response = anonymous.post(
        "/register",
        data={"username": "ayse", "display_name": "Ayşe", "password": PASSWORD, "confirm": PASSWORD},
        headers={"x-forwarded-proto": "https"},  # what the ingress sends on the live site
        follow_redirects=False,
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" in cookie

    plain = sign_in(anonymous, "ayse").headers["set-cookie"].lower()
    assert "secure" not in plain  # local http://localhost runs still work


# --- Cross-site requests -------------------------------------------------------------------


def test_a_form_posted_from_another_site_is_refused(client):
    response = client.post(
        "/projects", data={"name": "Planted"}, headers={"origin": "https://evil.example"}, follow_redirects=False
    )
    assert response.status_code == 403
    assert "Planted" not in client.get("/projects").text

    same_site = client.post(
        "/projects", data={"name": "Mine"}, headers={"origin": "http://testserver"}, follow_redirects=False
    )
    assert same_site.status_code == 303


def test_projects_list_shows_only_my_projects(client, browser):
    new_project(client, "Ayşe's project")
    mehmet = browser("mehmet", "Mehmet Kaya")
    new_project(mehmet, "Mehmet's project")
    page = mehmet.get("/projects").text
    assert "Mehmet&#39;s project" in page and "Ayşe&#39;s project" not in page
