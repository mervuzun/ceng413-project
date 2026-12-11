"""Functional requirements (block 2). Each one belongs to an epic of a project.

A requirement has no status column: its status is derived from the results of its
linked test cases every time a page is shown (app/execution/live_status.py, FR-21).
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.db import TITLE_MAX, Base, utc_now
from app.projects.models import Epic, Project

if TYPE_CHECKING:
    from app.sprints.models import Sprint
    from app.testcases.models import TestCase


class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(primary_key=True)
    epic_id: Mapped[int] = mapped_column(ForeignKey("epics.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    description: Mapped[str] = mapped_column(Text, default="")
    acceptance_criteria: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    epic: Mapped[Epic] = relationship(back_populates="requirements")
    # The link tables are defined in app/testcases/models.py and app/sprints/models.py.
    test_cases: Mapped[list["TestCase"]] = relationship(
        secondary="requirement_test_cases", back_populates="requirements", order_by="TestCase.id"
    )
    sprints: Mapped[list["Sprint"]] = relationship(
        secondary="sprint_requirements", back_populates="requirements", order_by="Sprint.id"
    )

    @property
    def key(self) -> str:
        """Short ID shown on pages, for example REQ-7."""
        return f"REQ-{self.id}"

    @property
    def project(self) -> Project:
        return self.epic.project


def requirements_of_project(session: Session, project_id: int) -> list[Requirement]:
    """All requirements under the epics of one project, oldest first."""
    query = (
        select(Requirement)
        .join(Epic)
        .where(Epic.project_id == project_id)
        .order_by(Requirement.id)
    )
    return list(session.scalars(query))
