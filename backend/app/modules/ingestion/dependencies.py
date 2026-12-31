from datetime import datetime, timezone

from fastapi import Depends, Header, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.rate_limit import rate_limiter
from app.core.security import hash_token
from app.modules.projects.models import APIKey, Environment, Project, ProjectStatus

MAX_ERROR_PAYLOAD_BYTES = 256 * 1024  # 256 KB


class IngestAuthContext:
    """Authenticated ingestion context bound to a specific project & environment."""

    def __init__(self, api_key: APIKey, project: Project, environment: Environment) -> None:
        self.api_key = api_key
        self.project = project
        self.environment = environment


def _extract_raw_key(
    x_traceiq_key: str | None = Header(default=None, alias="X-TraceIQ-Key"),
    authorization: str | None = Header(default=None),
) -> str:
    if x_traceiq_key:
        return x_traceiq_key.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    raise AppException(
        code="API_KEY_REQUIRED",
        message="Ingestion API key is required via X-TraceIQ-Key header.",
        status_code=status.HTTP_401_UNAUTHORIZED,
    )


async def enforce_error_payload_limit(request: Request) -> None:
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_ERROR_PAYLOAD_BYTES:
                raise AppException(
                    code="PAYLOAD_TOO_LARGE",
                    message="Error payload exceeds 256 KB limit.",
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                )
        except ValueError:
            pass
    body = await request.body()
    if len(body) > MAX_ERROR_PAYLOAD_BYTES:
        raise AppException(
            code="PAYLOAD_TOO_LARGE",
            message="Error payload exceeds 256 KB limit.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )


def authenticate_ingest_key(
    raw_key: str = Depends(_extract_raw_key),
    db: Session = Depends(get_db),
) -> IngestAuthContext:
    key_record = db.scalar(
        select(APIKey)
        .options(joinedload(APIKey.project), joinedload(APIKey.environment))
        .where(APIKey.key_hash == hash_token(raw_key))
    )
    if key_record is None or not key_record.is_active:
        raise AppException(
            code="INVALID_API_KEY",
            message="Invalid or revoked API key.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if key_record.project.status != ProjectStatus.ACTIVE.value:
        raise AppException(
            code="PROJECT_ARCHIVED",
            message="Target project is archived and not accepting events.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    rate_limiter.check(f"ingest:{key_record.id}", limit=1000, window_seconds=60)

    key_record.last_used_at = datetime.now(timezone.utc)
    db.commit()

    return IngestAuthContext(
        api_key=key_record,
        project=key_record.project,
        environment=key_record.environment,
    )
