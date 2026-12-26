"""Redact secrets from logs and inspector payloads."""

from __future__ import annotations

import re
from typing import Any

SECRET_KEYS = re.compile(
    r"(password|passwd|secret|token|authorization|private[_-]?key|api[_-]?key)",
    re.IGNORECASE,
)
PEM_RE = re.compile(
    r"-----BEGIN [A-Z ]+-----.*?-----END [A-Z ]+-----",
    re.DOTALL,
)
BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE)


def redact_text(value: str) -> str:
    """Mask credential-looking substrings in free text."""
    masked = PEM_RE.sub("[redacted-pem]", value)
    return BEARER_RE.sub(r"\1[redacted]", masked)


def redact(value: Any) -> Any:
    """Recursively redact mapping keys and string values."""
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            if SECRET_KEYS.search(str(key)):
                redacted[str(key)] = "[redacted]"
            else:
                redacted[str(key)] = redact(item)
        return redacted
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    return value
