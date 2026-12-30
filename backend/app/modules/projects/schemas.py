import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.projects.models import PlatformType, ProjectStatus

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ENV_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    platform: PlatformType = PlatformType.PYTHON

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Project name must be at least 2 characters.")
        return cleaned

    @field_validator("slug")
    @classmethod
    def clean_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if not SLUG_RE.match(cleaned):
            raise ValueError("Project identifier must use lowercase letters, numbers, and hyphens.")
        return cleaned


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    platform: PlatformType | None = None

    @field_validator("slug")
    @classmethod
    def clean_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if not SLUG_RE.match(cleaned):
            raise ValueError("Project identifier must use lowercase letters, numbers, and hyphens.")
        return cleaned


class EnvironmentCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=64)
    is_default: bool = False

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not ENV_RE.match(cleaned):
            raise ValueError("Environment name must be lowercase alphanumeric with hyphens or underscores.")
        return cleaned


class EnvironmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    is_default: bool
    created_at: datetime


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    platform: PlatformType
    status: ProjectStatus
    environments: list[EnvironmentResponse]
    active_key_count: int
    created_at: datetime
    updated_at: datetime


class APIKeyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    environment_id: uuid.UUID
    scopes: list[str] = Field(
        default_factory=lambda: [
            "ingest:errors",
            "ingest:transactions",
            "ingest:logs",
            "ingest:metrics",
        ]
    )


class APIKeyResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    environment_id: uuid.UUID
    environment_name: str
    name: str
    key_prefix: str
    scopes: list[str]
    is_active: bool
    last_used_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class APIKeyCreatedResponse(BaseModel):
    api_key: APIKeyResponse
    raw_key: str


class IntegrationGuideResponse(BaseModel):
    project_id: uuid.UUID
    project_slug: str
    platform: PlatformType
    ingest_endpoint: str
    install_command: str
    code_snippet: str
