from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "traceiq",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks.ingest_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_default_queue="ingest",
)


@celery_app.task(name="traceiq.ping")
def ping_task() -> str:
    """Simple worker liveness task."""
    return "pong"
