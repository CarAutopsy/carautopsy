"""Server-side credential loading for flight provider adapters.

Credentials are read only from environment variables.  No secret value is
ever printed, logged, serialized, or stored.  The module exposes presence
checks and redaction helpers so callers can build safe error messages.

Environment variables:
    IGNAV_API_KEY    - Ignav primary provider API key
    SERPAPI_API_KEY  - SerpApi Google Flights secondary provider API key
"""
from __future__ import annotations

import os
import re
from typing import Optional

_IGNAV_KEY_NAME = "IGNAV_API_KEY"
_SERPAPI_KEY_NAME = "SERPAPI_API_KEY"

_BEARER_RE = re.compile(r"Bearer\s+\S+", re.IGNORECASE)
_KEY_VALUE_RE = re.compile(
    r"(?i)(api[_-]?key|access[_-]?token|secret|authorization)([\"'\s:=]+)([^\s,;\"'}]+)"
)


def read_ignav_key(environ: Optional[dict[str, str]] = None) -> Optional[str]:
    """Return the Ignav API key from the environment, or None if absent."""
    source = os.environ if environ is None else environ
    value = source.get(_IGNAV_KEY_NAME)
    return value if isinstance(value, str) and value.strip() else None


def read_serpapi_key(environ: Optional[dict[str, str]] = None) -> Optional[str]:
    """Return the SerpApi API key from the environment, or None if absent."""
    source = os.environ if environ is None else environ
    value = source.get(_SERPAPI_KEY_NAME)
    return value if isinstance(value, str) and value.strip() else None


def ignav_key_present(environ: Optional[dict[str, str]] = None) -> bool:
    """Return True if an Ignav API key is configured in the environment."""
    return read_ignav_key(environ) is not None


def serpapi_key_present(environ: Optional[dict[str, str]] = None) -> bool:
    """Return True if a SerpApi API key is configured in the environment."""
    return read_serpapi_key(environ) is not None


def redact(text: object, secret: Optional[str] = None) -> str:
    """Return a log-safe rendering of arbitrary text.

    Replaces any occurrence of ``secret`` and common secret-carrying
    patterns (Bearer tokens, api_key=, authorization: etc.) with placeholders.
    Never returns a secret value.
    """
    value = str(text)
    if secret:
        value = value.replace(secret, "[REDACTED]")
    value = _BEARER_RE.sub("Bearer [REDACTED]", value)
    value = _KEY_VALUE_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", value)
    return value


def safe_error(exc: BaseException, secret: Optional[str] = None) -> str:
    """Classify an exception without emitting its (possibly sensitive) body."""
    return f"{type(exc).__name__}: {redact(getattr(exc, 'code', str(exc)), secret)}"
