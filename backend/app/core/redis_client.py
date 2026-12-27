from typing import Any

import redis

from app.core.config import get_settings


def get_redis_client() -> redis.Redis:
    """Create a Redis client with short connection/socket timeouts."""
    settings = get_settings()
    return redis.Redis.from_url(
        settings.REDIS_URL,
        socket_connect_timeout=1.5,
        socket_timeout=1.5,
        decode_responses=True,
    )


def check_redis_health() -> dict[str, Any]:
    """Verify real Redis connectivity via PING."""
    try:
        client = get_redis_client()
        pong = client.ping()
        return {"status": "up" if pong else "down"}
    except Exception as exc:
        return {"status": "down", "error": str(exc)}
