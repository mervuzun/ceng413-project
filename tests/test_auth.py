"""Sign up, sign in, sign out, and how sessions and passwords are protected (OPT-1)."""

import hashlib
from datetime import timedelta

from sqlalchemy import select, update

import app.auth.routes as auth_routes
from app.auth.models import LoginFailure, LoginSession, SecurityAnswer, User
from app.auth.security import hash_password, verify_password
from app.auth.sessions import COOKIE_NAME
from app.db import SessionLocal, utc_now
from helpers import ANSWER, PASSWORD, QUESTION, new_project, register, signup_form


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


def sign_up(client, username="mehmet", name="Mehmet Kaya", **changes):
    return client.post("/register", data=signup_form(username, name, **changes), follow_redirects=False)


def test_sign_up_checks_its_input(anonymous):
    assert "Username: 3 to 32 characters" in sign_up(anonymous, username="me").text
    assert "Username: 3 to 32 characters" in sign_up(anonymous, username="mehmet kaya").text
    assert "Full name is required." in sign_up(anonymous, name="  ").text
    assert "Password must be 8 to 128 characters." in sign_up(anonymous, password="Short1", confirm="Short1").text
    assert "The two passwords do not match." in sign_up(anonymous, confirm="Something-Else-1").text
    assert sign_up(anonymous).status_code == 303
    response = sign_up(anonymous, username="MEHMET", email="other@example.com")
    assert response.status_code == 400 and "That username is taken." in response.text


def test_a_valid_sign_up_stores_the_cleaned_fields(anonymous):
    response = sign_up(anonymous, "Ali.Veli", "  Ayşe   Nur O’Brien ", email=" Ali@Example.COM ", password="Güvenli5Şifre")
    assert response.status_code == 303, response.text
    with SessionLocal() as session:
        user = session.scalars(select(User).where(User.username == "ali.veli")).one()
    assert user.display_name == "Ayşe Nur O’Brien" and user.email == "ali@example.com"


def test_sign_up_rejects_a_bad_full_name(anonymous):
    for name in ("A", "Ali3 Veli", "Ali  - Veli", "Ali_Veli", "x" * 101):
        response = sign_up(anonymous, name=name)
        assert response.status_code == 400 and "Full name" in response.text, name


def test_sign_up_rejects_a_bad_username(anonymous):
    for username in ("ab", "ali..veli", "_ali", "ali_", "ali veli", "a" * 33, "ayşe"):
        response = sign_up(anonymous, username=username, email="ok@example.com")
        assert response.status_code == 400 and "Username: 3 to 32 characters" in response.text, username


def test_sign_up_rejects_a_bad_email(anonymous):
    too_long = "a" * 245 + "@example.com"
    for email in ("", "ali", "ali@", "ali@example", "ali@example.c", "ali..x@example.com", "ali@ex..com"):
        response = sign_up(anonymous, email=email)
        assert response.status_code == 400 and "Enter a valid email address." in response.text, email
    response = sign_up(anonymous, email=too_long)
    assert response.status_code == 400 and "Email must be at most 254 characters." in response.text


def test_sign_up_rejects_a_weak_password(anonymous):
    cases = {
        "Short1a": "Password must be 8 to 128 characters.",
        "A1" + "a" * 127: "Password must be 8 to 128 characters.",
        "alllower1": "Password must contain an uppercase letter.",
        "ALLUPPER1": "Password must contain a lowercase letter.",
        "NoDigitsHere": "Password must contain a digit.",
        "Mehmet1x": "Password must not be the same as your username or email.",  # username mehmet1x
    }
    for password, message in cases.items():
        response = sign_up(anonymous, username="mehmet1x", password=password)
        assert response.status_code == 400 and message in response.text, password
    same_as_email = sign_up(anonymous, username="mehmet1x", email="ali1@ex.co", password="Ali1@ex.co")
    assert same_as_email.status_code == 400 and "same as your username or email" in same_as_email.text


def test_sign_up_rejects_a_password_with_spaces(anonymous):
    for password in (" Correct-Horse-7", "Correct-Horse-7 ", "Correct Horse-7", "Correct\tHorse-7", "Correct\u00a0Horse-7"):
        response = sign_up(anonymous, password=password)
        assert response.status_code == 400 and "Password must not contain spaces." in response.text, repr(password)


def test_sign_up_rejects_an_email_that_is_already_registered(anonymous):
    assert sign_up(anonymous, "mehmet", email="mehmet@example.com").status_code == 303
    anonymous.post("/logout")
    response = sign_up(anonymous, "mehmet2", email="MEHMET@example.com")
    assert response.status_code == 400 and "That email is already registered." in response.text


def test_sign_up_needs_a_question_from_the_list_and_an_answer(anonymous):
    for question in ("", "mother_maiden_name"):
        response = sign_up(anonymous, question=question)
        assert response.status_code == 400 and "Pick a security question from the list." in response.text
    for answer in ("", "   ", "x"):
        response = sign_up(anonymous, answer=answer)
        assert response.status_code == 400 and "The answer must be 2 to 100 characters." in response.text, answer


def test_the_security_answer_is_stored_only_as_a_hash(client):
    with SessionLocal() as session:
        row = session.scalars(select(SecurityAnswer)).one()
    assert row.question_key == QUESTION and row.answer_hash.startswith("scrypt$")
    assert row.answer_hash != ANSWER and ANSWER.lower() not in row.answer_hash.lower()


def test_users_with_an_older_username_still_sign_in(anonymous):
    """Usernames made before the stricter sign-up rule (demo.pm, a trailing underscore) still work."""
    with SessionLocal() as session:
        for username in ("demo.pm", "old_"):
            session.add(User(username=username, display_name="Old User", password_hash=hash_password(PASSWORD)))
        session.commit()
    for username in ("demo.pm", "old_"):
        assert sign_in(anonymous, username).status_code == 303, username
        anonymous.post("/logout")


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


# --- Sign-in limit: 5 failures in 15 minutes lock a username ----------------------------

LOCKED = "Too many attempts. Try again in 15 minutes."


def fail_five_times(client, username):
    for _ in range(5):
        response = sign_in(client, username, "Wrong-Pass-1")
        assert response.status_code == 400 and "Wrong username or password." in response.text


def move_clock(monkeypatch, minutes):
    later = utc_now() + timedelta(minutes=minutes)
    monkeypatch.setattr(auth_routes, "utc_now", lambda: later)


def test_five_failed_sign_ins_lock_even_the_right_password(client, monkeypatch):
    client.post("/logout")
    fail_five_times(client, "ayse")
    locked = sign_in(client, "AYSE ")  # the right password; same username after lower case and trim
    assert locked.status_code == 429 and LOCKED in locked.text
    with SessionLocal() as session:
        assert len(session.scalars(select(LoginFailure)).all()) == 5  # locked tries are not counted

    move_clock(monkeypatch, 16)
    assert sign_in(client, "ayse").status_code == 303


def test_an_unknown_username_is_locked_the_same_way(anonymous):
    fail_five_times(anonymous, "nobody")
    response = sign_in(anonymous, "nobody")
    assert response.status_code == 429 and LOCKED in response.text


def test_a_long_username_is_cut_to_32_characters(anonymous):
    fail_five_times(anonymous, "x" * 40)
    with SessionLocal() as session:
        assert {row.username for row in session.scalars(select(LoginFailure))} == {"x" * 32}
    assert sign_in(anonymous, "x" * 32).status_code == 429


def test_a_successful_sign_in_resets_the_count(client):
    client.post("/logout")
    for _ in range(4):
        sign_in(client, "ayse", "Wrong-Pass-1")
    assert sign_in(client, "ayse").status_code == 303
    client.post("/logout")
    for _ in range(4):
        sign_in(client, "ayse", "Wrong-Pass-1")
    assert sign_in(client, "ayse").status_code == 303  # would be the 9th failure without the reset
    with SessionLocal() as session:
        assert session.scalars(select(LoginFailure)).all() == []


def test_old_failures_are_deleted_by_the_next_failure(anonymous, monkeypatch):
    fail_five_times(anonymous, "nobody")
    move_clock(monkeypatch, 16)
    sign_in(anonymous, "someone", "Wrong-Pass-1")  # any username's failure cleans up
    with SessionLocal() as session:
        assert [row.username for row in session.scalars(select(LoginFailure))] == ["someone"]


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
        data=signup_form("ayse", "Ayşe"),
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
