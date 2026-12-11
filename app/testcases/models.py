"""Test cases and their steps (block 3).

A test case belongs to a project and is linked to any number of its requirements
(many-to-many through requirement_test_cases). Its steps keep their order in `position`
(1, 2, 3, ...), which the routes keep without gaps.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Table, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.db import TITLE_MAX, Base, utc_now
from app.projects.models import Project

if TYPE_CHECKING:
    from app.execution.models import TestRun
    from app.requirements.models import Requirement

# Which test case checks which requirement. The pair is the primary key, so a link exists once.
requirement_test_cases = Table(
    "requirement_test_cases",
    Base.metadata,
    Column("requirement_id", ForeignKey("requirements.id", ondelete="CASCADE"), primary_key=True),
    Column("test_case_id", ForeignKey("test_cases.id", ondelete="CASCADE"), primary_key=True),
)


class TestCase(Base):
    __tablename__ = "test_cases"
    __test__ = False  # tells pytest this is not a test class, despite the name

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    preconditions: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped[Project] = relationship()
    steps: Mapped[list["TestStep"]] = relationship(
        back_populates="test_case", cascade="all, delete-orphan", order_by="TestStep.position"
    )
    requirements: Mapped[list["Requirement"]] = relationship(
        secondary=requirement_test_cases, back_populates="test_cases", order_by="Requirement.id"
    )
    # Block 5: every run is kept, oldest first, so the last one is the latest.
    runs: Mapped[list["TestRun"]] = relationship(
        back_populates="test_case", cascade="all, delete-orphan", order_by="TestRun.id"
    )

    @property
    def key(self) -> str:
        """Short ID shown on pages, for example TC-3."""
        return f"TC-{self.id}"


class TestStep(Base):
    __tablename__ = "test_steps"
    __test__ = False

    id: Mapped[int] = mapped_column(primary_key=True)
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(Text)
    expected: Mapped[str] = mapped_column(Text)

    test_case: Mapped[TestCase] = relationship(back_populates="steps")


def cases_of_project(session: Session, project_id: int) -> list[TestCase]:
    """All test cases of one project, oldest first."""
    query = select(TestCase).where(TestCase.project_id == project_id).order_by(TestCase.id)
    return list(session.scalars(query))
