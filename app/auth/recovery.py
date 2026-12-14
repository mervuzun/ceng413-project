"""Forgot password (with the security question, no email) and the account security page.

Reset, in two steps:
1. /forgot-password asks for the username and shows that account's one security question.
2. /forgot-password/reset checks the answer and sets the new password in one POST. It then
   ends every session of the account, so whoever was signed in with the old password is out.

Five wrong answers in 15 minutes lock the reset of that account for 15 minutes, even for the
right answer. Answers and passwords are never logged or stored as text.
"""

from datetime import timedelta

from fastapi import APIRouter, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.auth.models import LoginSession, ResetFailure, SecurityAnswer, User
from app.auth.routes import SecretField
from app.auth.security import hash_password, verify_password
from app.auth.sessions import CurrentUser
from app.auth.validation import SECURITY_QUESTIONS, normalize_answer, validate_password, validate_security_answer
from app.common import FormText, SessionDep, redirect_to
from app.db import utc_now
from app.web import templates

router = APIRouter()

MAX_FAILURES = 5
LOCK_WINDOW = timedelta(minutes=15)
NO_QUESTION = "This account has no security question. Ask a project manager or the team to help."
WRONG_ANSWER = "The answer does not match."
LOCKED = "Too many attempts. Try again in 15 minutes."


def account_and_answer(session: Session, username: str) -> tuple[User | None, SecurityAnswer | None]:
    user = session.scalars(select(User).where(User.username == username.strip().lower())).first()
    if user is None:
        return None, None
    return user, session.scalars(select(SecurityAnswer).where(SecurityAnswer.user_id == user.id)).first()


def recent_failures(session: Session, user: User) -> int:
    since = utc_now() - LOCK_WINDOW
    query = select(func.count()).where(ResetFailure.user_id == user.id, ResetFailure.created_at > since)
    return session.scalar(query) or 0


def render_step_one(request: Request, username: str = "", error: str | None = None, status_code: int = 200):
    context = {"values": {"username": username}, "error": error}
    return templates.TemplateResponse(request, "auth/forgot.html", context, status_code=status_code)


def render_step_two(request: Request, user: User, answer: SecurityAnswer, error: str | None = None, status_code: int = 200):
    context = {"username": user.username, "question": SECURITY_QUESTIONS[answer.question_key], "error": error}
    return templates.TemplateResponse(request, "auth/forgot_answer.html", context, status_code=status_code)


@router.get("/forgot-password")
def forgot_form(request: Request):
    return render_step_one(request)


@router.post("/forgot-password")
def forgot_question(request: Request, session: SessionDep, username: FormText = ""):
    """Step 1: show the account's question. An unknown username gets the no-question message too."""
    user, answer = account_and_answer(session, username)
    if user is None or answer is None:
        return render_step_one(request, username.strip().lower(), NO_QUESTION, status_code=400)
    return render_step_two(request, user, answer)


@router.post("/forgot-password/reset")
def reset_password(
    request: Request,
    session: SessionDep,
    username: FormText = "",
    answer: SecretField = None,
    password: SecretField = None,
    confirm: SecretField = None,
):
    """Step 2: check the answer and set the new password, in one POST."""
    password, confirm = password or "", confirm or ""
    user, stored = account_and_answer(session, username)
    if user is None or stored is None:
        return render_step_one(request, username.strip().lower(), NO_QUESTION, status_code=400)
    if recent_failures(session, user) >= MAX_FAILURES:
        return render_step_two(request, user, stored, LOCKED, status_code=429)
    # The new password is checked first: it is not a secret, so its error says nothing about the answer.
    error = validate_password(password, confirm, user.username, user.email)
    if error:
        return render_step_two(request, user, stored, error, status_code=400)
    # verify_password always runs the full scrypt hash and compares in constant time.
    if not verify_password(normalize_answer(answer or ""), stored.answer_hash):
        session.add(ResetFailure(user_id=user.id, created_at=utc_now()))
        session.commit()
        return render_step_two(request, user, stored, WRONG_ANSWER, status_code=400)
    user.password_hash = hash_password(password)
    session.execute(delete(LoginSession).where(LoginSession.user_id == user.id))  # sign out everywhere
    session.execute(delete(ResetFailure).where(ResetFailure.user_id == user.id))
    session.commit()
    return redirect_to("/login")


# --- Account security: pick or change the question -----------------------------------------


def render_security(request: Request, session: Session, user: User, values: dict | None = None,
                    error: str | None = None, status_code: int = 200):
    current = session.scalars(select(SecurityAnswer).where(SecurityAnswer.user_id == user.id)).first()
    context = {
        "questions": SECURITY_QUESTIONS,
        "current": SECURITY_QUESTIONS[current.question_key] if current else None,
        "values": values or {"question": current.question_key if current else ""},
        "error": error,
    }
    return templates.TemplateResponse(request, "auth/account_security.html", context, status_code=status_code)


@router.get("/account/security")
def security_form(request: Request, session: SessionDep, user: CurrentUser):
    return render_security(request, session, user)


@router.post("/account/security")
def save_security_question(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
    question: FormText = "",
    answer: SecretField = None,
    current_password: SecretField = None,
):
    """Save or replace the user's one question. Needs the current password, so a browser left
    signed in is not enough to set an answer and then reset the password."""
    values = {"question": question}
    if not verify_password(current_password or "", user.password_hash):
        return render_security(request, session, user, values, "Your current password is wrong.", status_code=400)
    normalized = normalize_answer(answer or "")
    error = validate_security_answer(question, normalized)
    if error:
        return render_security(request, session, user, values, error, status_code=400)
    row = session.scalars(select(SecurityAnswer).where(SecurityAnswer.user_id == user.id)).first()
    if row is None:
        row = SecurityAnswer(user_id=user.id)
        session.add(row)
    row.question_key = question
    row.answer_hash = hash_password(normalized)
    session.commit()
    return redirect_to("/account/security")
