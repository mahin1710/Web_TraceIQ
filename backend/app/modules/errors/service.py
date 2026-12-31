import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.modules.errors.fingerprint import compute_error_fingerprint
from app.modules.errors.models import ErrorEvent, ErrorGroup, ErrorGroupStatus, ErrorLevel
from app.modules.errors.schemas import (
    ErrorEventResponse,
    ErrorGroupDetailResponse,
    ErrorGroupResponse,
    ErrorGroupUpdateRequest,
    ErrorOverviewResponse,
    PaginatedErrorEventsResponse,
    PaginatedErrorGroupsResponse,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def process_error_event(db: Session, payload: dict[str, Any]) -> ErrorEvent | None:
    """Persist a sanitized error event, deduplicate by external_event_id, and group by fingerprint."""
    project_id = uuid.UUID(str(payload["project_id"]))
    env_id = uuid.UUID(str(payload["environment_id"])) if payload.get("environment_id") else None
    env_name = str(payload.get("environment_name") or "production")
    external_event_id = payload.get("external_event_id")

    if external_event_id:
        existing_evt = db.scalar(
            select(ErrorEvent).where(
                ErrorEvent.project_id == project_id,
                ErrorEvent.external_event_id == external_event_id,
            )
        )
        if existing_evt is not None:
            return None

    occurred_at_raw = payload.get("occurred_at")
    occurred_at = (
        datetime.fromisoformat(occurred_at_raw)
        if isinstance(occurred_at_raw, str)
        else occurred_at_raw or _utcnow()
    )
    occurred_at = _as_utc(occurred_at)

    stack_trace: list[dict[str, Any]] = payload.get("stack_trace") or []
    file_name = payload.get("file_name")
    function_name = payload.get("function_name")
    line_number = payload.get("line_number")

    if not stack_trace and (file_name or function_name or line_number is not None):
        stack_trace = [
            {
                "file_name": file_name or "<unknown>",
                "function_name": function_name or "<module>",
                "line_number": line_number,
                "code_context": None,
            }
        ]
    elif stack_trace and not file_name:
        top = stack_trace[-1]
        file_name = top.get("file_name")
        function_name = top.get("function_name")
        line_number = top.get("line_number")

    exception_type = str(payload["exception_type"])
    message = str(payload["message"])
    level = str(payload.get("level") or ErrorLevel.ERROR.value)

    fingerprint = compute_error_fingerprint(
        exception_type=exception_type,
        message=message,
        stack_trace=stack_trace,
        file_name=file_name,
        function_name=function_name,
    )

    group = db.scalar(
        select(ErrorGroup).where(
            ErrorGroup.project_id == project_id,
            ErrorGroup.fingerprint == fingerprint,
        )
    )

    culprit = f"{file_name}:{function_name}" if file_name and function_name else file_name
    title = f"{exception_type}: {message}"[:255]

    if group is None:
        group = ErrorGroup(
            project_id=project_id,
            fingerprint=fingerprint,
            title=title,
            exception_type=exception_type,
            culprit=culprit[:255] if culprit else None,
            level=level,
            status=ErrorGroupStatus.UNRESOLVED.value,
            event_count=1,
            first_seen=occurred_at,
            last_seen=occurred_at,
        )
        db.add(group)
        db.flush()
    else:
        group.event_count += 1
        if occurred_at < _as_utc(group.first_seen):
            group.first_seen = occurred_at
        if occurred_at >= _as_utc(group.last_seen):
            group.last_seen = occurred_at
        if group.status == ErrorGroupStatus.RESOLVED.value:
            group.status = ErrorGroupStatus.UNRESOLVED.value

    event = ErrorEvent(
        project_id=project_id,
        group_id=group.id,
        environment_id=env_id,
        environment_name=env_name,
        external_event_id=external_event_id,
        exception_type=exception_type,
        message=message,
        level=level,
        stack_trace=stack_trace,
        file_name=file_name,
        function_name=function_name,
        line_number=line_number,
        request_url=payload.get("request_url"),
        http_method=payload.get("http_method"),
        request_context=payload.get("request_context"),
        trace_id=payload.get("trace_id"),
        user_identifier=payload.get("user_identifier"),
        release=payload.get("release"),
        tags=payload.get("tags") or {},
        occurred_at=occurred_at,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def get_error_overview(db: Session, project_id: uuid.UUID) -> ErrorOverviewResponse:
    total_groups = (
        db.scalar(select(func.count(ErrorGroup.id)).where(ErrorGroup.project_id == project_id))
        or 0
    )
    unresolved_count = (
        db.scalar(
            select(func.count(ErrorGroup.id)).where(
                ErrorGroup.project_id == project_id,
                ErrorGroup.status == ErrorGroupStatus.UNRESOLVED.value,
            )
        )
        or 0
    )
    resolved_count = (
        db.scalar(
            select(func.count(ErrorGroup.id)).where(
                ErrorGroup.project_id == project_id,
                ErrorGroup.status == ErrorGroupStatus.RESOLVED.value,
            )
        )
        or 0
    )
    ignored_count = (
        db.scalar(
            select(func.count(ErrorGroup.id)).where(
                ErrorGroup.project_id == project_id,
                ErrorGroup.status == ErrorGroupStatus.IGNORED.value,
            )
        )
        or 0
    )
    total_events = (
        db.scalar(select(func.count(ErrorEvent.id)).where(ErrorEvent.project_id == project_id))
        or 0
    )
    cutoff = _utcnow() - timedelta(hours=24)
    events_last_24h = (
        db.scalar(
            select(func.count(ErrorEvent.id)).where(
                ErrorEvent.project_id == project_id,
                ErrorEvent.occurred_at >= cutoff,
            )
        )
        or 0
    )
    top_groups = db.scalars(
        select(ErrorGroup)
        .where(ErrorGroup.project_id == project_id)
        .order_by(ErrorGroup.event_count.desc(), ErrorGroup.last_seen.desc())
        .limit(5)
    ).all()

    return ErrorOverviewResponse(
        total_groups=int(total_groups),
        unresolved_count=int(unresolved_count),
        resolved_count=int(resolved_count),
        ignored_count=int(ignored_count),
        total_events=int(total_events),
        events_last_24h=int(events_last_24h),
        top_groups=[ErrorGroupResponse.model_validate(g) for g in top_groups],
    )


def list_error_groups(
    db: Session,
    project_id: uuid.UUID,
    status_filter: ErrorGroupStatus | None = None,
    level_filter: ErrorLevel | None = None,
    environment: str | None = None,
    search: str | None = None,
    sort: str = "last_seen",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedErrorGroupsResponse:
    stmt = select(ErrorGroup).where(ErrorGroup.project_id == project_id)

    if status_filter is not None:
        stmt = stmt.where(ErrorGroup.status == status_filter.value)
    if level_filter is not None:
        stmt = stmt.where(ErrorGroup.level == level_filter.value)
    if environment:
        env_group_ids = select(ErrorEvent.group_id).where(
            ErrorEvent.project_id == project_id,
            ErrorEvent.environment_name == environment.strip().lower(),
        )
        stmt = stmt.where(ErrorGroup.id.in_(env_group_ids))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                ErrorGroup.title.ilike(pattern),
                ErrorGroup.exception_type.ilike(pattern),
                ErrorGroup.culprit.ilike(pattern),
            )
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    if sort == "event_count":
        stmt = stmt.order_by(ErrorGroup.event_count.desc(), ErrorGroup.last_seen.desc())
    elif sort == "first_seen":
        stmt = stmt.order_by(ErrorGroup.first_seen.desc())
    else:
        stmt = stmt.order_by(ErrorGroup.last_seen.desc())

    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return PaginatedErrorGroupsResponse(
        items=[ErrorGroupResponse.model_validate(r) for r in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


def get_error_group_detail(
    db: Session, project_id: uuid.UUID, group_id: uuid.UUID
) -> ErrorGroupDetailResponse:
    group = db.scalar(
        select(ErrorGroup).where(ErrorGroup.id == group_id, ErrorGroup.project_id == project_id)
    )
    if group is None:
        raise AppException(
            code="ERROR_GROUP_NOT_FOUND",
            message="Error group not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    latest = db.scalar(
        select(ErrorEvent)
        .where(ErrorEvent.group_id == group.id, ErrorEvent.project_id == project_id)
        .order_by(ErrorEvent.occurred_at.desc())
        .limit(1)
    )

    return ErrorGroupDetailResponse(
        group=ErrorGroupResponse.model_validate(group),
        latest_event=ErrorEventResponse.model_validate(latest) if latest else None,
    )


def list_group_events(
    db: Session, project_id: uuid.UUID, group_id: uuid.UUID, page: int = 1, page_size: int = 20
) -> PaginatedErrorEventsResponse:
    group = db.scalar(
        select(ErrorGroup).where(ErrorGroup.id == group_id, ErrorGroup.project_id == project_id)
    )
    if group is None:
        raise AppException(
            code="ERROR_GROUP_NOT_FOUND",
            message="Error group not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    stmt = select(ErrorEvent).where(
        ErrorEvent.group_id == group_id, ErrorEvent.project_id == project_id
    )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(ErrorEvent.occurred_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedErrorEventsResponse(
        items=[ErrorEventResponse.model_validate(r) for r in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


def update_error_group(
    db: Session, project_id: uuid.UUID, group_id: uuid.UUID, payload: ErrorGroupUpdateRequest
) -> ErrorGroupResponse:
    group = db.scalar(
        select(ErrorGroup).where(ErrorGroup.id == group_id, ErrorGroup.project_id == project_id)
    )
    if group is None:
        raise AppException(
            code="ERROR_GROUP_NOT_FOUND",
            message="Error group not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if payload.status is not None:
        group.status = payload.status.value
    if payload.assigned_to is not None:
        group.assigned_to = payload.assigned_to

    db.commit()
    db.refresh(group)
    return ErrorGroupResponse.model_validate(group)
