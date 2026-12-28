import threading
import time
from collections import defaultdict, deque

from fastapi import Request, status

from app.core.exceptions import AppException
from app.core.redis_client import get_redis_client


class RateLimiter:
    """Sliding-window rate limiter using Redis with in-memory fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._memory_buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        """Raise 429 AppException if key exceeds limit within window_seconds."""
        if self._check_redis(key, limit, window_seconds):
            return
        self._check_memory(key, limit, window_seconds)

    def _check_redis(self, key: str, limit: int, window_seconds: int) -> bool:
        try:
            client = get_redis_client()
            redis_key = f"traceiq:rl:{key}"
            count = client.incr(redis_key)
            if count == 1:
                client.expire(redis_key, window_seconds)
            if count > limit:
                raise AppException(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests. Please try again later.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            return True
        except AppException:
            raise
        except Exception:
            return False

    def _check_memory(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._memory_buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise AppException(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests. Please try again later.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            bucket.append(now)

    def reset(self) -> None:
        """Clear in-memory buckets (used in automated tests)."""
        with self._lock:
            self._memory_buckets.clear()


rate_limiter = RateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def auth_rate_limit(scope: str, limit: int = 20, window_seconds: int = 60):
    """FastAPI dependency factory for authentication endpoint rate limiting."""

    async def _dependency(request: Request) -> None:
        ip = get_client_ip(request)
        rate_limiter.check(f"auth:{scope}:{ip}", limit=limit, window_seconds=window_seconds)

    return _dependency
