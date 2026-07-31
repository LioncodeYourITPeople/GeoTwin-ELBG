"""HTTP retry helpers for external data source clients."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

import httpx

from sources.exceptions import SourceNotFoundError, SourceOperationError

T = TypeVar("T")

_RETRYABLE_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})


def _status_code(exc: BaseException) -> int | None:
    if isinstance(exc, SourceOperationError) and exc.status_code is not None:
        return exc.status_code
    if isinstance(exc, SourceOperationError):
        for code in _RETRYABLE_STATUS_CODES:
            if f"({code})" in str(exc):
                return code
    return None


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, SourceNotFoundError):
        return False
    if isinstance(exc, SourceOperationError) and exc.retryable is False:
        return False
    if isinstance(exc, httpx.TimeoutException | httpx.NetworkError):
        return True
    return _status_code(exc) in _RETRYABLE_STATUS_CODES


def _retry_delay(
    exc: BaseException,
    *,
    attempt: int,
    base_delay: float,
    max_delay: float,
) -> float:
    if isinstance(exc, SourceOperationError) and exc.retry_after is not None:
        return min(max_delay, max(exc.retry_after, 0.0))

    status = _status_code(exc)
    # CDSE openEO rate-limits aggressively; use a slower ladder for 429.
    if status == 429:
        return min(max_delay, max(base_delay, 5.0) * (2 ** (attempt - 1)))
    return min(max_delay, base_delay * (2 ** (attempt - 1)))


async def with_retry(
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
) -> T:
    """Run an async operation with exponential backoff on transient failures."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    last_error: BaseException | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await operation()
        except BaseException as exc:
            last_error = exc
            if attempt >= max_attempts or not _is_retryable(exc):
                raise
            delay = _retry_delay(
                exc,
                attempt=attempt,
                base_delay=base_delay,
                max_delay=max_delay,
            )
            await asyncio.sleep(delay)

    assert last_error is not None
    raise last_error
