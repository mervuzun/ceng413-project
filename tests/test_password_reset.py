"""Forgot password with the security question, and the account security page."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

import app.auth.recovery as recovery
from app.auth.models import LoginSession, ResetFailure, SecurityAnswer, User
from app.auth.security import hash_password
from app.db import SessionLocal, utc_now
from app.main import app
from helpers import ANSWER, PASSWORD, register

NEW_PASSWORD = "Brand-New-Pass9"


def reset(client, username="ayse", answer=ANSWER, password=NEW_PASSWORD, confirm=None):
    data = {"username": username, "answer": answer, "password": password, "confirm": confirm or password}
    return client.post("/forgot-password/reset", data=data, follow_redirects=False)


def sign_in(client, username="ayse", password=PASSWORD):
    return client.post("/login", data={"username": username, "password": password}, follow_redirects=False)


def add_old_account(username="demo.pm"):
    """An account made before security questions: no email, no question."""
    with SessionLocal() as session:
        session.add(User(username=username, display_name="Demo PM", password_hash=hash_password(PASSWORD)))
        session.commit()


# --- Step 1: the username ------------------------------------------------------------------


def test_sign_in_page_links_to_forgot_password(anonymous):
    assert 'href="/forgot-password"' in anonymous.get("/login").text
    assert anonymous.get("/forgot-password").status_code == 200


def test_step_one_shows_the_question_the_user_picked(client):
    other = TestClient(app)
    response = other.post("/forgot-password", data={"username": " AYSE "})
    assert response.status_code == 200
    assert "What was the name of your first pet?" in response.text
    assert "What is your favorite book?" not in response.text


def test_an_account_without_a_question_gets_the_help_message(client):
    add_old_account()
    message = "This account has no security question. Ask a project manager or the team to help."
    for username in ("demo.pm", "nobody"):  # an unknown username gets the same answer
        response = client.post("/forgot-password", data={"username": username})
        assert response.status_code == 400 and message in response.text, username
        assert reset(client, username).status_code == 400


# --- Step 2: answer and new password ----------------------------------------------------------


def test_a_reset_ends_old_sessions_and_the_new_password_works(client):
    other = TestClient(app)
    response = reset(other)
    assert response.status_code == 303 and response.headers["location"] == "/login"

    assert client.get("/projects", follow_redirects=False).status_code == 303  # Ayşe's browser is signed out
    with SessionLocal() as session:
        assert session.scalars(select(LoginSession)).all() == []
    assert sign_in(other, password=PASSWORD).status_code == 400
    assert sign_in(other, password=NEW_PASSWORD).status_code == 303


def test_the_answer_ignores_case_spaces_and_turkish_i(anonymous):
    register(anonymous, "kitapsever", "Kitap Sever", question="favorite_book", answer="  Kitap  Isparta ")
    assert reset(anonymous, "kitapsever", answer="KİTAP ısparta").status_code == 303


def test_a_wrong_answer_gets_one_general_message(client):
    response = reset(client, answer="Boncuk")
    assert response.status_code == 400 and "The answer does not match." in response.text
    assert sign_in(TestClient(app), password=PASSWORD).status_code == 303  # password unchanged


def test_the_new_password_follows_the_sign_up_rule(client):
    for password in (" Brand-New-Pass9", "Brand-New-Pass9 ", "Brand New-Pass9"):
        response = reset(client, password=password)
        assert response.status_code == 400 and "Password must not contain spaces." in response.text, repr(password)
    response = reset(client, password="nouppercase1")
    assert response.status_code == 400 and "Password must contain an uppercase letter." in response.text
    response = reset(client, confirm="Other-Pass-99")
    assert response.status_code == 400 and "The two passwords do not match." in response.text
    with SessionLocal() as session:
        assert session.scalars(select(ResetFailure)).all() == []  # not counted as wrong answers


def test_five_wrong_answers_lock_the_reset_for_15_minutes(client, monkeypatch):
    for _ in range(5):
        assert reset(client, answer="wrong").status_code == 400
    locked = reset(client)  # the right answer, but locked
    assert locked.status_code == 429 and "Too many attempts. Try again in 15 minutes." in locked.text
    assert sign_in(TestClient(app), password=PASSWORD).status_code == 303  # still the old password

    later = utc_now() + timedelta(minutes=16)
    monkeypatch.setattr(recovery, "utc_now", lambda: later)
    assert reset(client).status_code == 303
    with SessionLocal() as session:
        assert session.scalars(select(ResetFailure)).all() == []  # a successful reset clears them


# --- Account security page -----------------------------------------------------------------


def test_account_security_needs_sign_in(anonymous):
    assert anonymous.get("/account/security", follow_redirects=False).status_code == 303
    response = anonymous.post("/account/security", data={"question": "first_pet", "answer": "Pamuk"}, follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/login"


def test_account_security_needs_the_current_password(client):
    assert 'href="/account/security"' in client.get("/projects").text
    data = {"question": "favorite_book", "answer": "Sefiller"}
    for current in (None, "", "Wrong-Pass-1"):
        form = data if current is None else data | {"current_password": current}
        response = client.post("/account/security", data=form, follow_redirects=False)
        assert response.status_code == 400 and "Your current password is wrong." in response.text
    with SessionLocal() as session:
        assert session.scalars(select(SecurityAnswer.question_key)).one() == "first_pet"  # unchanged


def test_an_old_account_adds_a_question_and_can_then_reset(anonymous):
    add_old_account()
    sign_in(anonymous, "demo.pm")
    assert "You have no security question yet" in anonymous.get("/account/security").text
    bad = anonymous.post("/account/security", data={"question": "secret_code", "answer": "x1", "current_password": PASSWORD})
    assert bad.status_code == 400 and "Pick a security question from the list." in bad.text

    data = {"question": "favorite_teacher", "answer": "Yılmaz", "current_password": PASSWORD}
    assert anonymous.post("/account/security", data=data, follow_redirects=False).status_code == 303
    assert "What is the surname of your favorite teacher?" in anonymous.get("/account/security").text
    assert reset(anonymous, "demo.pm", answer="YILMAZ").status_code == 303


def test_changing_the_question_replaces_the_old_answer(client):
    data = {"question": "favorite_book", "answer": "Sefiller", "current_password": PASSWORD}
    assert client.post("/account/security", data=data, follow_redirects=False).status_code == 303
    with SessionLocal() as session:
        assert session.scalars(select(SecurityAnswer.question_key)).all() == ["favorite_book"]  # still one row
    assert reset(client, answer=ANSWER).status_code == 400
    assert reset(client, answer="sefiller").status_code == 303
