"""Tables for projects and their epics (main requirements)."""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import TITLE_MAX, Base, utc_now

if TYPE_CHECKING:
    from app.requirements.models import Requirement


class Priority(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# Lower number = shown first.
PRIORITY_RANK = {Priority.CRITICAL: 0, Priority.HIGH: 1, Priority.MEDIUM: 2, Priority.LOW: 3}


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(TITLE_MAX))
    description: Mapped[str] = mapped_column(Text, default="")
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    epics: Mapped[list["Epic"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )

    def epics_by_priority(self) -> list["Epic"]:
        return sorted(self.epics, key=lambda epic: (PRIORITY_RANK[Priority(epic.priority)], epic.id))


class Epic(Base):
    __tablename__ = "epics"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    description: Mapped[str] = mapped_column(Text, default="")
    # Stored as text ("high", ...); routes only accept values of Priority.
    priority: Mapped[str] = mapped_column(String(20), default=Priority.MEDIUM.value)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped[Project] = relationship(back_populates="epics")
    # Block 2. Only a link in Python: the epics table itself has no new column.
    requirements: Mapped[list["Requirement"]] = relationship(
        back_populates="epic", order_by="Requirement.id"
    )
