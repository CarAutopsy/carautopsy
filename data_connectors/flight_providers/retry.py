"""Bounded retry handling for flight provider HTTP calls.

Retries transient HTTP statuses and network timeouts with exponential
backoff plus jitter, bounded by max_delay.  A valid Retry-After header
takes precedence over exponential backoff.  All attempts are counted so
callers can report retry_count in the normalized offer contract.
"""
from __future__ import annotations

import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable, Optional

import requests

TRANSIENT_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504})


def _retry_after_seconds(response: requests.Response) -> Optional[float]:
    """Return a valid Retry-After delay in seconds, or None when absent/invalid."""
    value = response.headers.get("Retry-After")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


class FlightRetryError(RuntimeError):
    """Raised after all retries for one flight provider request are exhausted."""

    def __init__(self, code: str, last_error: Optional[BaseException] = None,
                 attempts: int = 0):
        self.code = code
        self.attempts = attempts
        super().__init__(code)


def _default_transport(method: str, url: str, headers: dict[str, str],
                       timeout: tuple[float, float],
                       json: Optional[dict] = None) -> requests.Response:
    return requests.request(method, url, headers=headers, timeout=timeout, json=json)


def request_with_retry(
    *,
    method: str,
    url: str,
    headers: dict[str, str],
    max_attempts: int = 4,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    timeout: tuple[float, float] = (10.0, 30.0),
    transport: Optional[Callable[[str, str, dict[str, str], tuple[float, float], Optional[dict]], requests.Response]] = None,
    sleeper: Optional[Callable[[float], None]] = None,
    json: Optional[dict] = None,
) -> dict:
    """Execute an HTTP request with bounded retries.

    Returns a dict with keys:
        response  - the final requests.Response
        attempts  - number of attempts made
        retry_count - number of retries (attempts - 1)
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    transport = transport or _default_transport
    sleep = sleeper or time.sleep

    last_error: Optional[BaseException] = None
    attempts = 0

    for attempt in range(1, max_attempts + 1):
        attempts = attempt
        response = None
        try:
            response = transport(method, url, headers, timeout, json=json)
            if response.status_code not in TRANSIENT_HTTP_STATUSES and not (500 <= response.status_code <= 599):
                response.raise_for_status()
                return {"response": response, "attempts": attempts, "retry_count": attempts - 1}

            if attempt == max_attempts:
                response.raise_for_status()

            retry_after = _retry_after_seconds(response)
            exponential = min(max_delay, base_delay * (2 ** (attempt - 1)))
            jitter = random.uniform(0.5, 1.5)
            delay = min(max_delay, retry_after) if retry_after is not None else min(max_delay, exponential + jitter)
            status = response.status_code
            response.close()
            print(
                f"flight provider: transient HTTP {status}; retrying in {delay:.1f}s "
                f"(attempt {attempt + 1}/{max_attempts})."
            )
        except requests.exceptions.Timeout as exc:
            last_error = exc
            if attempt == max_attempts:
                raise FlightRetryError("TIMEOUT", last_error, attempts) from exc
            exponential = min(max_delay, base_delay * (2 ** (attempt - 1)))
            delay = min(max_delay, exponential + random.uniform(0.5, 1.5))
            print(
                f"flight provider: network timeout ({type(exc).__name__}); "
                f"retrying in {delay:.1f}s (attempt {attempt + 1}/{max_attempts})."
            )
        except requests.exceptions.ConnectionError as exc:
            last_error = exc
            if attempt == max_attempts:
                raise FlightRetryError("TRANSPORT_FAILURE", last_error, attempts) from exc
            exponential = min(max_delay, base_delay * (2 ** (attempt - 1)))
            delay = min(max_delay, exponential + random.uniform(0.5, 1.5))
            print(
                f"flight provider: connection error ({type(exc).__name__}); "
                f"retrying in {delay:.1f}s (attempt {attempt + 1}/{max_attempts})."
            )

        sleep(delay)

    raise FlightRetryError("RETRYABLE_FAILURE", last_error, attempts)
