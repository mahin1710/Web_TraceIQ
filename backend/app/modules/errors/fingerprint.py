import hashlib
import re
from typing import Any

UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
NUM_RE = re.compile(r"\b\d+\b")
WS_RE = re.compile(r"\s+")


def normalize_error_message(message: str) -> str:
    """Normalize dynamic IDs and numbers in error messages for stable grouping."""
    text = UUID_RE.sub("<uuid>", message.strip())
    text = HEX_RE.sub("<hex>", text)
    text = NUM_RE.sub("<num>", text)
    text = WS_RE.sub(" ", text)
    return text[:512]


def compute_error_fingerprint(
    exception_type: str,
    message: str,
    stack_trace: list[dict[str, Any]],
    file_name: str | None = None,
    function_name: str | None = None,
) -> str:
    """Generate deterministic SHA-256 fingerprint from exception type, normalized message, and top frames."""
    normalized_msg = normalize_error_message(message)

    relevant_frames: list[str] = []
    for frame in stack_trace[-3:]:
        fname = str(frame.get("file_name") or "")
        fn = str(frame.get("function_name") or "")
        if fname or fn:
            relevant_frames.append(f"{fname}:{fn}")

    if not relevant_frames and (file_name or function_name):
        relevant_frames.append(f"{file_name or ''}:{function_name or ''}")

    raw = "|".join([exception_type.strip(), normalized_msg, *relevant_frames])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
