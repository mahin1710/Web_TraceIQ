from datetime import datetime, timezone

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.redis_client import check_redis_health

router = APIRouter(tags=["Health"])


def build_health_payload() -> tuple[dict[str, object], int]:
    """Run real infrastructure checks and return payload + HTTP status code."""
    settings = get_settings()
    db_health = check_database_health()
    redis_health = check_redis_health()

    all_up = db_health["status"] == "up" and redis_health["status"] == "up"
    overall_status = "ok" if all_up else "degraded"
    http_status = status.HTTP_200_OK if all_up else status.HTTP_503_SERVICE_UNAVAILABLE

    payload: dict[str, object] = {
        "status": overall_status,
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dependencies": {
            "database": db_health,
            "redis": redis_health,
        },
    }
    return payload, http_status


@router.get("/health", summary="API v1 Health Check")
async def api_v1_health() -> JSONResponse:
    """Verify API v1 and real PostgreSQL/Redis connectivity."""
    payload, http_status = build_health_payload()
    return JSONResponse(status_code=http_status, content=payload)
