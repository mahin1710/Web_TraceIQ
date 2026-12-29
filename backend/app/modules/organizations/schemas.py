import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.organizations.models import OrgRole

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def normalize_slug(value: str) -> str:
    slug = value.strip().lower()
    if not SLUG_RE.match(slug):
        raise ValueError("Slug must contain lowercase letters, numbers, and hyphens only.")
    return slug


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    billing_email: EmailStr | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Organization name must be at least 2 characters.")
        return cleaned

    @field_validator("slug")
    @classmethod
    def clean_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_slug(value)


class OrganizationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    billing_email: EmailStr | None = None

    @field_validator("slug")
    @classmethod
    def clean_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_slug(value)


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    billing_email: str | None
    plan: str
    my_role: OrgRole
    member_count: int
    created_at: datetime
    updated_at: datetime


class MemberResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    job_title: str | None
    role: OrgRole
    joined_at: datetime


class MemberRoleUpdateRequest(BaseModel):
    role: OrgRole


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role: OrgRole = OrgRole.DEVELOPER
    expires_in_days: int = Field(default=7, ge=1, le=30)


class InvitationAcceptRequest(BaseModel):
    token: str = Field(min_length=16, max_length=512)


class InvitationResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    email: EmailStr
    role: OrgRole
    status: str
    invited_by_email: str | None
    expires_at: datetime
    created_at: datetime


class TeamActivityResponse(BaseModel):
    id: uuid.UUID
    action: str
    target_type: str
    target_id: str | None
    actor_email: str | None
    actor_name: str | None
    details: dict
    created_at: datetime
