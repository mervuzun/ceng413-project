"""Test runs and step results (block 5).

Every run is kept (history, FR-23). A step result stores a copy of the step's text as it
was during the run, so editing or deleting a step later does not rewrite history.
`step_id` still points at the live step, so the traceability view can show the latest
result of each current step; it becomes NULL if that step is deleted.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import TITLE_MAX, Base, utc_now

if TYPE_CHECKING:
    from app.testcases.models import TestCase


class TestRun(Base):
    __tablename__ = "test_runs"
    __test__ = False  # tells pytest this is not a test class, despite the name

    id: Mapped[int] = mapped_column(primary_key=True)
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), index=True)
    executed_by: Mapped[str] = mapped_column(String(TITLE_MAX))
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    test_case: Mapped["TestCase"] = relationship(back_populates="runs")
    results: Mapped[list["StepResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="StepResult.position"
    )


class StepResult(Base):
    __tablename__ = "step_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id", ondelete="CASCADE"), index=True)
    step_id: Mapped[int | None] = mapped_column(
        ForeignKey("test_steps.id", ondelete="SET NULL"), index=True, nullable=True
    )
    # Copy of the step at run time.
    position: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(Text)
    expected: Mapped[str] = mapped_column(Text)
    # "passed", "failed", or NULL when the tester left the step without a result.
    outcome: Mapped[str | None] = mapped_column(String(20), nullable=True)
    actual: Mapped[str] = mapped_column(Text, default="")

    run: Mapped[TestRun] = relationship(back_populates="results")
