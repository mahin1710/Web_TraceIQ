import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.auth.schemas import MessageResponse
from app.modules.organizations import service
from app.modules.organizations.dependencies import OrgContext, require_org_role
from app.modules.organizations.models import OrgRole
from app.modules.organizations.schemas import (
    InvitationAcceptRequest,
    InvitationCreateRequest,
    InvitationResponse,
    MemberResponse,
    MemberRoleUpdateRequest,
    OrganizationCreateRequest,
    OrganizationResponse,
    OrganizationUpdateRequest,
    TeamActivityResponse,
)

router = APIRouter(prefix="/orgs", tags=["Organizations"])


@router.get("", response_model=list[OrganizationResponse])
def list_orgs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrganizationResponse]:
    return service.list_user_organizations(db, current_user)


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_org(
    payload: OrganizationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    return service.create_organization(db, current_user, payload)


@router.post("/invitations/accept", response_model=OrganizationResponse)
def accept_invitation(
    payload: InvitationAcceptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    return service.accept_invitation(db, current_user, payload.token)


@router.get("/{org_id}", response_model=OrganizationResponse)
def get_org(
    ctx: OrgContext = Depends(require_org_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    return service.get_organization_detail(db, ctx.organization, ctx.role)


@router.patch("/{org_id}", response_model=OrganizationResponse)
def update_org(
    payload: OrganizationUpdateRequest,
    ctx: OrgContext = Depends(require_org_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    return service.update_organization(db, ctx.organization, ctx.user, ctx.role, payload)


@router.delete("/{org_id}", response_model=MessageResponse)
def delete_org(
    ctx: OrgContext = Depends(require_org_role(OrgRole.OWNER)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_organization(db, ctx.organization)
    return MessageResponse(message="Organization deleted.")


@router.get("/{org_id}/members", response_model=list[MemberResponse])
def list_members(
    ctx: OrgContext = Depends(require_org_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> list[MemberResponse]:
    return service.list_members(db, ctx.organization.id)


@router.patch("/{org_id}/members/{member_id}", response_model=MemberResponse)
def update_member_role(
    member_id: uuid.UUID,
    payload: MemberRoleUpdateRequest,
    ctx: OrgContext = Depends(require_org_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MemberResponse:
    return service.update_member_role(
        db, ctx.organization.id, ctx.user, ctx.role, member_id, payload.role
    )


@router.delete("/{org_id}/members/{member_id}", response_model=MessageResponse)
def remove_member(
    member_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.remove_member(db, ctx.organization.id, ctx.user, ctx.role, member_id)
    return MessageResponse(message="Member removed from organization.")


@router.get("/{org_id}/invitations", response_model=list[InvitationResponse])
def list_invitations(
    ctx: OrgContext = Depends(require_org_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> list[InvitationResponse]:
    return service.list_invitations(db, ctx.organization.id)


@router.post(
    "/{org_id}/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_invitation(
    payload: InvitationCreateRequest,
    ctx: OrgContext = Depends(require_org_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InvitationResponse:
    return service.create_invitation(db, ctx.organization, ctx.user, ctx.role, payload)


@router.delete("/{org_id}/invitations/{invitation_id}", response_model=MessageResponse)
def revoke_invitation(
    invitation_id: uuid.UUID,
    ctx: OrgContext = Depends(require_org_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.revoke_invitation(db, ctx.organization.id, ctx.user, invitation_id)
    return MessageResponse(message="Invitation revoked.")


@router.get("/{org_id}/activities", response_model=list[TeamActivityResponse])
def list_activities(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: OrgContext = Depends(require_org_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> list[TeamActivityResponse]:
    return service.list_team_activities(db, ctx.organization.id, limit=limit)
