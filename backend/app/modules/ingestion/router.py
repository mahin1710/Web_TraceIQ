import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.redaction import redact_sensitive_data, sanitize_text
from app.modules.errors.schemas import IngestAcceptedResponse, IngestErrorRequest
from app.modules.ingestion.dependencies import (
    IngestAuthContext,
    authenticate_ingest_key,
    enforce_error_payload_limit,
)
from app.modules.projects.models import Environment
from app.workers.tasks.ingest_tasks import enqueue_error_event

router = APIRouter(prefix="/ingest", tags=["Ingestion"])


@router.post(
    "/errors",
    response_model=IngestAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(enforce_error_payload_limit)],
)
def ingest_error(
    payload: IngestErrorRequest,
    ctx: IngestAuthContext = Depends(authenticate_ingest_key),
    db: Session = Depends(get_db),
) -> IngestAcceptedResponse:
    if "ingest:errors" not in (ctx.api_key.scopes or []):
        raise AppException(
            code="INSUFFICIENT_KEY_SCOPE",
            message="API key does not have ingest:errors scope.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    target_env = ctx.environment
    if payload.environment and payload.environment != ctx.environment.name:
        matched_env = db.scalar(
            select(Environment).where(
                Environment.project_id == ctx.project.id,
                Environment.name == payload.environment,
            )
        )
        if matched_env is not None:
            target_env = matched_env

    external_event_id = payload.event_id or uuid.uuid4().hex
    occurred_at = payload.timestamp or datetime.now(timezone.utc)

    sanitized_frames = [
        {
            "file_name": sanitize_text(frame.file_name, 500),
            "function_name": sanitize_text(frame.function_name, 255),
            "line_number": frame.line_number,
            "code_context": sanitize_text(frame.code_context, 2000)
            if frame.code_context
            else None,
        }
        for frame in payload.stack_trace
    ]

    event_payload = {
        "project_id": str(ctx.project.id),
        "environment_id": str(target_env.id),
        "environment_name": payload.environment or target_env.name,
        "external_event_id": external_event_id,
        "exception_type": sanitize_text(payload.exception_type, 128),
        "message": sanitize_text(payload.message, 8192),
        "level": payload.level.value,
        "stack_trace": sanitized_frames,
        "file_name": sanitize_text(payload.file_name, 500) if payload.file_name else None,
        "function_name": sanitize_text(payload.function_name, 255)
        if payload.function_name
        else None,
        "line_number": payload.line_number,
        "request_url": sanitize_text(payload.request_url, 1000) if payload.request_url else None,
        "http_method": payload.http_method,
        "request_context": redact_sensitive_data(payload.request_context)
        if payload.request_context
        else None,
        "trace_id": sanitize_text(payload.trace_id, 128) if payload.trace_id else None,
        "user_identifier": sanitize_text(payload.user_identifier, 255)
        if payload.user_identifier
        else None,
        "release": sanitize_text(payload.release, 64) if payload.release else None,
        "tags": redact_sensitive_data(payload.tags),
        "occurred_at": occurred_at.isoformat(),
    }

    enqueue_error_event(event_payload, db=db)
    return IngestAcceptedResponse(status="accepted", event_id=external_event_id)
