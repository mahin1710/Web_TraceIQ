import uuid

from fastapi import Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.organizations.models import (
    Organization,
    OrganizationMember,
    OrgRole,
    ROLE_RANK,
)


class OrgContext:
    """Verified organization membership context for tenant-isolated endpoints."""

    def __init__(self, organization: Organization, membership: OrganizationMember, user: User) -> None:
        self.organization = organization
        self.membership = membership
        self.user = user
        self.role = OrgRole(membership.role)


def get_org_context(
    org_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrgContext:
    org = db.get(Organization, org_id)
    if org is None:
        raise AppException(
            code="ORGANIZATION_NOT_FOUND",
            message="Organization not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    membership = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == current_user.id,
        )
    )
    if membership is None:
        raise AppException(
            code="TENANT_ACCESS_DENIED",
            message="You do not have access to this organization.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return OrgContext(organization=org, membership=membership, user=current_user)


def require_org_role(min_role: OrgRole):
    """Dependency factory enforcing minimum RBAC role within the target organization."""

    def _dependency(ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
        if ROLE_RANK[ctx.role] < ROLE_RANK[min_role]:
            raise AppException(
                code="INSUFFICIENT_ORG_ROLE",
                message=f"Requires {min_role.value} role or higher.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return ctx

    return _dependency
