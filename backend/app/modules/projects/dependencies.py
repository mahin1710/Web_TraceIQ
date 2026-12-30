import uuid

from fastapi import Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.organizations.models import OrganizationMember, OrgRole, ROLE_RANK
from app.modules.projects.models import Project


class ProjectContext:
    """Verified project & organization membership context for tenant-isolated endpoints."""

    def __init__(self, project: Project, membership: OrganizationMember, user: User) -> None:
        self.project = project
        self.membership = membership
        self.user = user
        self.role = OrgRole(membership.role)


def get_project_context(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectContext:
    project = db.get(Project, project_id)
    if project is None:
        raise AppException(
            code="PROJECT_NOT_FOUND",
            message="Project not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    membership = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == project.organization_id,
            OrganizationMember.user_id == current_user.id,
        )
    )
    if membership is None:
        raise AppException(
            code="TENANT_ACCESS_DENIED",
            message="You do not have access to this project.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return ProjectContext(project=project, membership=membership, user=current_user)


def require_project_role(min_role: OrgRole):
    """Dependency factory enforcing minimum organization role on project endpoints."""

    def _dependency(ctx: ProjectContext = Depends(get_project_context)) -> ProjectContext:
        if ROLE_RANK[ctx.role] < ROLE_RANK[min_role]:
            raise AppException(
                code="INSUFFICIENT_ORG_ROLE",
                message=f"Requires {min_role.value} role or higher.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return ctx

    return _dependency
