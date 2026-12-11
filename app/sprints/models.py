"""Sprints (block 4).

A sprint belongs to a project and holds some of its requirements (many-to-many through
sprint_requirements, so an unfinished requirement can move on to the next sprint).
Its state only moves forward: planned -> active -> closed. A closed sprint is read-only.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import Column, Date, DateTime, ForeignKey, String, Table, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.db import TITLE_MAX, Base, utc_now
from app.projects.models import Project

if TYPE_CHECKING:
    from app.requirements.models import Requirement


class SprintState(StrEnum):
    PLANNED = "planned"
    ACTIVE = "active"
    CLOSED = "closed"


# The only allowed moves. A closed sprint has no next state.
NEXT_STATE = {SprintState.PLANNED: SprintState.ACTIVE, SprintState.ACTIVE: SprintState.CLOSED}

sprint_requirements = Table(
    "sprint_requirements",
    Base.metadata,
    Column("sprint_id", ForeignKey("sprints.id", ondelete="CASCADE"), primary_key=True),
    Column("requirement_id", ForeignKey("requirements.id", ondelete="CASCADE"), primary_key=True),
)


class Sprint(Base):
    __tablename__ = "sprints"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(TITLE_MAX))
    goal: Mapped[str] = mapped_column(Text, default="")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    # Stored as text ("planned", ...); routes only set values of SprintState.
    state: Mapped[str] = mapped_column(String(20), default=SprintState.PLANNED.value)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped[Project] = relationship()
    requirements: Mapped[list["Requirement"]] = relationship(
        secondary=sprint_requirements, back_populates="sprints", order_by="Requirement.id"
    )

    @property
    def next_state(self) -> SprintState | None:
        return NEXT_STATE.get(SprintState(self.state))


def sprints_of_project(session: Session, project_id: int) -> list[Sprint]:
    """All sprints of one project, by start date."""
    query = select(Sprint).where(Sprint.project_id == project_id).order_by(Sprint.start_date, Sprint.id)
    return list(session.scalars(query))
