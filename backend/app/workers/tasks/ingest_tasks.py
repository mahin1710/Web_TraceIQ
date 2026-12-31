import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.redis_client import check_redis_health
from app.modules.errors.service import process_error_event
from app.workers.celery_app import celery_app

logger = logging.getLogger("traceiq.workers.ingest")


@celery_app.task(name="traceiq.ingest_error_event")
def ingest_error_event_task(payload: dict[str, Any]) -> str | None:
    """Celery task to persist and group a sanitized error event."""
    db = SessionLocal()
    try:
        event = process_error_event(db, payload)
        return str(event.id) if event else None
    finally:
        db.close()


def enqueue_error_event(payload: dict[str, Any], db: Session) -> None:
    """Dispatch error event to Celery/Redis when available; fall back to inline processing."""
    redis_status = check_redis_health()
    if redis_status.get("status") == "up":
        try:
            ingest_error_event_task.delay(payload)
            return
        except Exception as exc:
            logger.warning("Celery dispatch failed, processing inline: %s", exc)

    process_error_event(db, payload)
