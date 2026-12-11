"""Users, their login sessions and their role in each project (OPT-1).

All three are new tables, so adding them changes nothing in the existing ones.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, utc_now
from app.projects.models import Project

USERNAME_MAX = 32
NAME_MAX = 100


class Role(StrEnum):
    """The three roles from the brief. Each member has exactly one role per project."""

    PM = "pm"
    ANALYST = "analyst"
    QA = "qa"


ROLE_LABELS = {Role.PM: "Project manager", Role.ANALYST: "Business analyst", Role.QA: "QA analyst"}


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Stored in lower case, so "Ayse" and "ayse" are the same account.
    username: Mapped[str] = mapped_column(String(USERNAME_MAX), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(NAME_MAX))
    # "scrypt$n$r$p$salt$hash" (app/auth/security.py); never the password itself.
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    @property
    def initials(self) -> str:
        """Up to two letters for the avatar in the top bar."""
        parts = self.display_name.split()
        return "".join(part[0] for part in parts[:2]).upper() or self.username[:2].upper()


class LoginSession(Base):
    """One signed-in browser. The cookie holds a random token; only its SHA-256 hash is stored here."""

    __tablename__ = "login_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()


class ProjectMember(Base):
    """A user's role in one project. The pair is the primary key: one role per user per project."""

    __tablename__ = "project_members"

    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    # Stored as text ("pm", ...); routes only set values of Role.
    role: Mapped[str] = mapped_column(String(20))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    user: Mapped[User] = relationship()
    project: Mapped[Project] = relationship()

    @property
    def role_label(self) -> str:
        return ROLE_LABELS[Role(self.role)]
