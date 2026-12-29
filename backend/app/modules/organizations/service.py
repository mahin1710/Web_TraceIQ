import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.email import email_service
from app.core.exceptions import AppException
from app.core.security import generate_opaque_token, hash_token
from app.modules.auth.models import User
from app.modules.organizations.models import (
    Organization,
    OrganizationInvitation,
    OrganizationMember,
    OrgRole,
    TeamActivity,
)
from app.modules.organizations.schemas import (
    InvitationCreateRequest,
    InvitationResponse,
    MemberResponse,
    OrganizationCreateRequest,
    OrganizationResponse,
    OrganizationUpdateRequest,
    TeamActivityResponse,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return base or "org"


def record_activity(
    db: Session,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        TeamActivity(
            organization_id=organization_id,
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or {},
        )
    )


def _to_org_response(db: Session, org: Organization, role: OrgRole) -> OrganizationResponse:
    member_count = db.scalar(
        select(func.count(OrganizationMember.id)).where(OrganizationMember.organization_id == org.id)
    ) or 0
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        description=org.description,
        billing_email=org.billing_email,
        plan=org.plan,
        my_role=role,
        member_count=int(member_count),
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


def list_user_organizations(db: Session, user: User) -> list[OrganizationResponse]:
    rows = db.execute(
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user.id)
        .order_by(Organization.created_at.asc())
    ).all()
    return [_to_org_response(db, org, OrgRole(role)) for org, role in rows]


def create_organization(
    db: Session, user: User, payload: OrganizationCreateRequest
) -> OrganizationResponse:
    base_slug = payload.slug or _slugify(payload.name)
    slug = base_slug
    if db.scalar(select(Organization).where(Organization.slug == slug)) is not None:
        if payload.slug:
            raise AppException(
                code="ORG_SLUG_EXISTS",
                message="An organization with this slug already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

    org = Organization(
        name=payload.name,
        slug=slug,
        description=payload.description,
        billing_email=payload.billing_email or user.email,
    )
    db.add(org)
    db.flush()

    db.add(
        OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role=OrgRole.OWNER.value,
        )
    )
    record_activity(
        db,
        organization_id=org.id,
        actor_id=user.id,
        action="organization.created",
        target_type="organization",
        target_id=str(org.id),
        details={"name": org.name, "slug": org.slug},
    )
    db.commit()
    db.refresh(org)
    return _to_org_response(db, org, OrgRole.OWNER)


def get_organization_detail(db: Session, org: Organization, role: OrgRole) -> OrganizationResponse:
    return _to_org_response(db, org, role)


def update_organization(
    db: Session,
    org: Organization,
    actor: User,
    role: OrgRole,
    payload: OrganizationUpdateRequest,
) -> OrganizationResponse:
    changes: dict[str, object] = {}
    if payload.name is not None and payload.name != org.name:
        org.name = payload.name
        changes["name"] = payload.name
    if payload.slug is not None and payload.slug != org.slug:
        existing = db.scalar(
            select(Organization).where(Organization.slug == payload.slug, Organization.id != org.id)
        )
        if existing is not None:
            raise AppException(
                code="ORG_SLUG_EXISTS",
                message="An organization with this slug already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        org.slug = payload.slug
        changes["slug"] = payload.slug
    if payload.description is not None:
        org.description = payload.description.strip() or None
        changes["description"] = org.description
    if payload.billing_email is not None:
        org.billing_email = str(payload.billing_email)
        changes["billing_email"] = org.billing_email

    if changes:
        record_activity(
            db,
            organization_id=org.id,
            actor_id=actor.id,
            action="organization.updated",
            target_type="organization",
            target_id=str(org.id),
            details={"fields": list(changes.keys())},
        )
    db.commit()
    db.refresh(org)
    return _to_org_response(db, org, role)


def delete_organization(db: Session, org: Organization) -> None:
    db.delete(org)
    db.commit()


def list_members(db: Session, org_id: uuid.UUID) -> list[MemberResponse]:
    rows = db.scalars(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.user))
        .where(OrganizationMember.organization_id == org_id)
        .order_by(OrganizationMember.created_at.asc())
    ).all()

    return [
        MemberResponse(
            id=row.id,
            user_id=row.user_id,
            email=row.user.email,
            full_name=row.user.full_name,
            job_title=row.user.job_title,
            role=OrgRole(row.role),
            joined_at=row.created_at,
        )
        for row in rows
    ]


def update_member_role(
    db: Session,
    org_id: uuid.UUID,
    actor: User,
    actor_role: OrgRole,
    member_id: uuid.UUID,
    new_role: OrgRole,
) -> MemberResponse:
    member = db.scalar(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.user))
        .where(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == org_id,
        )
    )
    if member is None:
        raise AppException(
            code="MEMBER_NOT_FOUND",
            message="Organization member not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    current_target_role = OrgRole(member.role)
    if actor_role != OrgRole.OWNER and (
        current_target_role == OrgRole.OWNER or new_role == OrgRole.OWNER
    ):
        raise AppException(
            code="FORBIDDEN",
            message="Only an Organization Owner can assign or modify the Owner role.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if current_target_role == OrgRole.OWNER and new_role != OrgRole.OWNER:
        owner_count = db.scalar(
            select(func.count(OrganizationMember.id)).where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.role == OrgRole.OWNER.value,
            )
        ) or 0
        if owner_count <= 1:
            raise AppException(
                code="LAST_OWNER_REQUIRED",
                message="Organization must retain at least one Owner.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    old_role = member.role
    member.role = new_role.value
    record_activity(
        db,
        organization_id=org_id,
        actor_id=actor.id,
        action="member.role_updated",
        target_type="member",
        target_id=str(member.id),
        details={"email": member.user.email, "from": old_role, "to": new_role.value},
    )
    db.commit()
    db.refresh(member)

    return MemberResponse(
        id=member.id,
        user_id=member.user_id,
        email=member.user.email,
        full_name=member.user.full_name,
        job_title=member.user.job_title,
        role=OrgRole(member.role),
        joined_at=member.created_at,
    )


def remove_member(
    db: Session,
    org_id: uuid.UUID,
    actor: User,
    actor_role: OrgRole,
    member_id: uuid.UUID,
) -> None:
    member = db.scalar(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.user))
        .where(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == org_id,
        )
    )
    if member is None:
        raise AppException(
            code="MEMBER_NOT_FOUND",
            message="Organization member not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    target_role = OrgRole(member.role)
    if target_role == OrgRole.OWNER and actor_role != OrgRole.OWNER:
        raise AppException(
            code="FORBIDDEN",
            message="Only an Organization Owner can remove another Owner.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if target_role == OrgRole.OWNER:
        owner_count = db.scalar(
            select(func.count(OrganizationMember.id)).where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.role == OrgRole.OWNER.value,
            )
        ) or 0
        if owner_count <= 1:
            raise AppException(
                code="LAST_OWNER_REQUIRED",
                message="Cannot remove the last Organization Owner.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    removed_email = member.user.email
    db.delete(member)
    record_activity(
        db,
        organization_id=org_id,
        actor_id=actor.id,
        action="member.removed",
        target_type="member",
        target_id=str(member_id),
        details={"email": removed_email},
    )
    db.commit()


def _invitation_status(inv: OrganizationInvitation, now: datetime) -> str:
    if inv.revoked_at is not None:
        return "revoked"
    if inv.accepted_at is not None:
        return "accepted"
    exp = _as_utc(inv.expires_at)
    if exp is not None and exp <= now:
        return "expired"
    return "pending"


def _to_invitation_response(inv: OrganizationInvitation, now: datetime) -> InvitationResponse:
    return InvitationResponse(
        id=inv.id,
        organization_id=inv.organization_id,
        email=inv.email,
        role=OrgRole(inv.role),
        status=_invitation_status(inv, now),
        invited_by_email=inv.invited_by.email if inv.invited_by else None,
        expires_at=inv.expires_at,
        created_at=inv.created_at,
    )


def create_invitation(
    db: Session,
    org: Organization,
    actor: User,
    actor_role: OrgRole,
    payload: InvitationCreateRequest,
) -> InvitationResponse:
    if payload.role == OrgRole.OWNER and actor_role != OrgRole.OWNER:
        raise AppException(
            code="FORBIDDEN",
            message="Only an Organization Owner can invite another Owner.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    normalized_email = payload.email.strip().lower()
    existing_member = db.scalar(
        select(OrganizationMember)
        .join(User, User.id == OrganizationMember.user_id)
        .where(
            OrganizationMember.organization_id == org.id,
            User.email == normalized_email,
        )
    )
    if existing_member is not None:
        raise AppException(
            code="ALREADY_MEMBER",
            message="User is already a member of this organization.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = _utcnow()
    raw_token = generate_opaque_token(32)
    inv = OrganizationInvitation(
        organization_id=org.id,
        invited_by_id=actor.id,
        email=normalized_email,
        role=payload.role.value,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(days=payload.expires_in_days),
    )
    db.add(inv)
    db.flush()

    record_activity(
        db,
        organization_id=org.id,
        actor_id=actor.id,
        action="invitation.created",
        target_type="invitation",
        target_id=str(inv.id),
        details={"email": normalized_email, "role": payload.role.value},
    )
    db.commit()
    db.refresh(inv)
    email_service.send_organization_invitation_email(
        normalized_email, org.name, payload.role.value, raw_token
    )
    return _to_invitation_response(inv, now)


def list_invitations(db: Session, org_id: uuid.UUID) -> list[InvitationResponse]:
    now = _utcnow()
    rows = db.scalars(
        select(OrganizationInvitation)
        .options(joinedload(OrganizationInvitation.invited_by))
        .where(OrganizationInvitation.organization_id == org_id)
        .order_by(OrganizationInvitation.created_at.desc())
    ).all()
    return [_to_invitation_response(row, now) for row in rows]


def revoke_invitation(
    db: Session, org_id: uuid.UUID, actor: User, invitation_id: uuid.UUID
) -> None:
    inv = db.scalar(
        select(OrganizationInvitation).where(
            OrganizationInvitation.id == invitation_id,
            OrganizationInvitation.organization_id == org_id,
        )
    )
    if inv is None:
        raise AppException(
            code="INVITATION_NOT_FOUND",
            message="Invitation not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if inv.accepted_at is not None:
        raise AppException(
            code="INVITATION_ALREADY_ACCEPTED",
            message="Accepted invitations cannot be revoked.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if inv.revoked_at is None:
        inv.revoked_at = _utcnow()
        record_activity(
            db,
            organization_id=org_id,
            actor_id=actor.id,
            action="invitation.revoked",
            target_type="invitation",
            target_id=str(inv.id),
            details={"email": inv.email},
        )
        db.commit()


def accept_invitation(db: Session, user: User, raw_token: str) -> OrganizationResponse:
    now = _utcnow()
    inv = db.scalar(
        select(OrganizationInvitation).where(
            OrganizationInvitation.token_hash == hash_token(raw_token)
        )
    )
    exp = _as_utc(inv.expires_at) if inv else None
    if (
        inv is None
        or inv.revoked_at is not None
        or inv.accepted_at is not None
        or exp is None
        or exp <= now
    ):
        raise AppException(
            code="INVALID_OR_EXPIRED_INVITATION",
            message="Invitation token is invalid, revoked, or expired.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if inv.email.lower() != user.email.lower():
        raise AppException(
            code="INVITATION_EMAIL_MISMATCH",
            message="This invitation was issued for a different email address.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    existing = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == inv.organization_id,
            OrganizationMember.user_id == user.id,
        )
    )
    if existing is None:
        db.add(
            OrganizationMember(
                organization_id=inv.organization_id,
                user_id=user.id,
                role=inv.role,
            )
        )

    inv.accepted_at = now
    record_activity(
        db,
        organization_id=inv.organization_id,
        actor_id=user.id,
        action="invitation.accepted",
        target_type="member",
        target_id=str(user.id),
        details={"email": user.email, "role": inv.role},
    )
    db.commit()

    org = db.get(Organization, inv.organization_id)
    assert org is not None
    return _to_org_response(db, org, OrgRole(inv.role))


def list_team_activities(db: Session, org_id: uuid.UUID, limit: int = 50) -> list[TeamActivityResponse]:
    rows = db.scalars(
        select(TeamActivity)
        .options(joinedload(TeamActivity.actor))
        .where(TeamActivity.organization_id == org_id)
        .order_by(TeamActivity.created_at.desc())
        .limit(limit)
    ).all()

    return [
        TeamActivityResponse(
            id=row.id,
            action=row.action,
            target_type=row.target_type,
            target_id=row.target_id,
            actor_email=row.actor.email if row.actor else None,
            actor_name=row.actor.full_name if row.actor else None,
            details=row.details,
            created_at=row.created_at,
        )
        for row in rows
    ]
