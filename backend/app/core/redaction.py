import re
from typing import Any

SENSITIVE_KEY_SUBSTRINGS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "set-cookie",
    "x-traceiq-key",
    "x-api-key",
    "credit_card",
    "card_number",
    "cvv",
    "ssn",
    "private_key",
)

BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
GH_TOKEN_RE = re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")
TIQ_KEY_RE = re.compile(r"\btiq_(?:prod|stg|dev)_[A-Za-z0-9_-]{16,}\b")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

REDACTED = "[REDACTED]"


def sanitize_text(value: str, max_length: int = 8192) -> str:
    """Strip control characters, redact inline secrets, and bound string length."""
    cleaned = CONTROL_CHARS_RE.sub("", value)
    cleaned = BEARER_RE.sub(f"Bearer {REDACTED}", cleaned)
    cleaned = JWT_RE.sub(REDACTED, cleaned)
    cleaned = GH_TOKEN_RE.sub(REDACTED, cleaned)
    cleaned = TIQ_KEY_RE.sub(REDACTED, cleaned)
    if len(cleaned) > max_length:
        return cleaned[: max_length - 3] + "..."
    return cleaned


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(sub in lowered for sub in SENSITIVE_KEY_SUBSTRINGS)


def redact_sensitive_data(data: Any, depth: int = 0) -> Any:
    """Recursively redact sensitive keys and inline tokens from telemetry payloads."""
    if depth > 12:
        return "[TRUNCATED]"
    if isinstance(data, dict):
        result: dict[str, Any] = {}
        for k, v in data.items():
            key_str = str(k)
            if _is_sensitive_key(key_str):
                result[key_str] = REDACTED
            else:
                result[key_str] = redact_sensitive_data(v, depth + 1)
        return result
    if isinstance(data, list):
        return [redact_sensitive_data(item, depth + 1) for item in data[:200]]
    if isinstance(data, str):
        return sanitize_text(data)
    return data
