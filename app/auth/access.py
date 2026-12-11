"""What each role may do in a project. Every route asks project_access() before it acts.

    Project manager   everything: project, epics, sprints, members, and the other roles' work
    Business analyst  requirements (create, edit, delete)
    QA analyst        test cases, steps, links to requirements, copies, and test runs

Every member can see everything in the project. Users who are not members see nothing
of it: the server answers 403, and the project is not in their list.
"""

from dataclasses import dataclass
from enum import StrEnum

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.auth.models import ROLE_LABELS, ProjectMember, Role, User
from app.projects.models import Project


class Action(StrEnum):
    MANAGE_PROJECT = "manage_project"  # edit, archive, epics, sprints, members
    EDIT_REQUIREMENTS = "edit_requirements"
    EDIT_TESTS = "edit_tests"  # test cases, steps, links, copies
    RUN_TESTS = "run_tests"


ALLOWED: dict[Role, frozenset[Action]] = {
    Role.PM: frozenset(Action),
    Role.ANALYST: frozenset({Action.EDIT_REQUIREMENTS}),
    Role.QA: frozenset({Action.EDIT_TESTS, Action.RUN_TESTS}),
}

# Used in the 403 message, after "Your role (...) cannot ...".
ACTION_TEXT = {
    Action.MANAGE_PROJECT: "manage the project, its epics, sprints or members",
    Action.EDIT_REQUIREMENTS: "change requirements",
    Action.EDIT_TESTS: "change test cases",
    Action.RUN_TESTS: "run tests",
}


@dataclass(frozen=True)
class Access:
    """A member's rights in one project. Templates use it to show only the buttons that work."""

    role: Role
    archived: bool

    def can(self, action: Action) -> bool:
        return action in ALLOWED[self.role]

    @property
    def role_label(self) -> str:
        return ROLE_LABELS[self.role]

    @property
    def can_manage(self) -> bool:
        """Manage rights, archived or not (archive and restore need it)."""
        return self.can(Action.MANAGE_PROJECT)

    # The shortcuts below are False in an archived project: it is read-only for everyone.
    @property
    def manage(self) -> bool:
        return not self.archived and self.can(Action.MANAGE_PROJECT)

    @property
    def requirements(self) -> bool:
        return not self.archived and self.can(Action.EDIT_REQUIREMENTS)

    @property
    def tests(self) -> bool:
        return not self.archived and self.can(Action.EDIT_TESTS)

    @property
    def run(self) -> bool:
        return not self.archived and self.can(Action.RUN_TESTS)


def project_access(session: Session, project: Project, user: User, action: Action | None = None) -> Access:
    """The user's access to the project; 403 if not a member, or if the role may not do `action`."""
    member = session.get(ProjectMember, (project.id, user.id))
    if member is None:
        raise HTTPException(
            status_code=403, detail="You are not a member of this project. Ask its project manager to add you."
        )
    access = Access(role=Role(member.role), archived=project.archived)
    if action is not None and not access.can(action):
        raise HTTPException(
            status_code=403, detail=f"Your role in this project ({access.role_label}) cannot {ACTION_TEXT[action]}."
        )
    return access
