"""Who is signed in: the session cookie, and the dependency every page uses to get the user.

The app stays stateless: a session is a row in the database, not memory in the process,
so any pod can serve any request and a restart signs nobody out.
"""

from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.models import LoginSession, User
from app.auth.security import new_token, token_hash
from app.common import SessionDep
from app.db import utc_now

COOKIE_NAME = "tracker_session"
SESSION_LIFETIME = timedelta(days=7)


class LoginRequired(Exception):
    """Raised when a page needs a signed-in user; app/main.py turns it into a redirect to /login."""


def user_for_token(session: Session, token: str) -> User | None:
    """The user of a valid, unexpired session token, or None."""
    query = (
        select(User)
        .join(LoginSession, LoginSession.user_id == User.id)
        .where(LoginSession.token_hash == token_hash(token), LoginSession.expires_at > utc_now())
    )
    return session.scalars(query).first()


def optional_user(request: Request, session: SessionDep) -> User | None:
    """The signed-in user, or None. Also kept on the request for the page header."""
    token = request.cookies.get(COOKIE_NAME)
    user = user_for_token(session, token) if token else None
    request.state.user = user
    return user


def current_user(request: Request, session: SessionDep) -> User:
    user = optional_user(request, session)
    if user is None:
        raise LoginRequired()
    return user


CurrentUser = Annotated[User, Depends(current_user)]
OptionalUser = Annotated[User | None, Depends(optional_user)]


def is_https(request: Request) -> bool:
    """Behind VibeHub's ingress the app sees plain HTTP; the proxy says the original scheme."""
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    return scheme.split(",")[0].strip() == "https"


def start_session(request: Request, response: Response, session: Session, user: User) -> None:
    """Sign the user in on this browser, with a new token (never one the browser already had)."""
    token = new_token()
    old_token = request.cookies.get(COOKIE_NAME)
    if old_token:  # signing in again replaces this browser's previous session
        session.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash(old_token)))
    session.execute(delete(LoginSession).where(LoginSession.expires_at <= utc_now()))  # housekeeping
    session.add(LoginSession(user=user, token_hash=token_hash(token), expires_at=utc_now() + SESSION_LIFETIME))
    session.commit()
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,  # page scripts cannot read it
        samesite="lax",  # other sites cannot post forms with it (CSRF)
        secure=is_https(request),  # sent over HTTPS only, when the site is on HTTPS
        path="/",
    )


def end_session(request: Request, response: Response, session: Session) -> None:
    """Sign out: the token stops working at once, even if someone copied the cookie."""
    token = request.cookies.get(COOKIE_NAME)
    if token:
        session.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash(token)))
        session.commit()
    response.delete_cookie(COOKIE_NAME, path="/")
