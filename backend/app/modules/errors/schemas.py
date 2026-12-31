import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.errors.models import ErrorGroupStatus, ErrorLevel


class StackFrameSchema(BaseModel):
    file_name: str = Field(min_length=1, max_length=500)
    function_name: str = Field(default="<module>", max_length=255)
    line_number: int | None = Field(default=None, ge=0)
    code_context: str | None = Field(default=None, max_length=2000)


class IngestErrorRequest(BaseModel):
    event_id: str | None = Field(default=None, max_length=128)
    exception_type: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=16000)
    level: ErrorLevel = ErrorLevel.ERROR
    stack_trace: list[StackFrameSchema] = Field(default_factory=list, max_length=100)
    file_name: str | None = Field(default=None, max_length=500)
    function_name: str | None = Field(default=None, max_length=255)
    line_number: int | None = Field(default=None, ge=0)
    environment: str | None = Field(default=None, max_length=64)
    timestamp: datetime | None = None
    release: str | None = Field(default=None, max_length=64)
    request_url: str | None = Field(default=None, max_length=1000)
    http_method: str | None = Field(default=None, max_length=16)
    request_context: dict[str, Any] | None = None
    trace_id: str | None = Field(default=None, max_length=128)
    user_identifier: str | None = Field(default=None, max_length=255)
    tags: dict[str, str] = Field(default_factory=dict)

    @field_validator("http_method")
    @classmethod
    def upper_method(cls, value: str | None) -> str | None:
        return value.strip().upper() if value else None

    @field_validator("environment")
    @classmethod
    def lower_env(cls, value: str | None) -> str | None:
        return value.strip().lower() if value else None


class IngestAcceptedResponse(BaseModel):
    status: str = "accepted"
    event_id: str


class ErrorEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    group_id: uuid.UUID
    environment_name: str
    external_event_id: str | None
    exception_type: str
    message: str
    level: ErrorLevel
    stack_trace: list[dict[str, Any]]
    file_name: str | None
    function_name: str | None
    line_number: int | None
    request_url: str | None
    http_method: str | None
    request_context: dict[str, Any] | None
    trace_id: str | None
    user_identifier: str | None
    release: str | None
    tags: dict[str, Any]
    occurred_at: datetime


class ErrorGroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    fingerprint: str
    title: str
    exception_type: str
    culprit: str | None
    level: ErrorLevel
    status: ErrorGroupStatus
    assigned_to: uuid.UUID | None
    event_count: int
    first_seen: datetime
    last_seen: datetime


class ErrorGroupDetailResponse(BaseModel):
    group: ErrorGroupResponse
    latest_event: ErrorEventResponse | None


class PaginatedErrorGroupsResponse(BaseModel):
    items: list[ErrorGroupResponse]
    total: int
    page: int
    page_size: int


class PaginatedErrorEventsResponse(BaseModel):
    items: list[ErrorEventResponse]
    total: int
    page: int
    page_size: int


class ErrorGroupUpdateRequest(BaseModel):
    status: ErrorGroupStatus | None = None
    assigned_to: uuid.UUID | None = None


class ErrorOverviewResponse(BaseModel):
    total_groups: int
    unresolved_count: int
    resolved_count: int
    ignored_count: int
    total_events: int
    events_last_24h: int
    top_groups: list[ErrorGroupResponse]
