"""Retry helpers for transient Scorpio broker failures."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

import httpx

from broker.exceptions import BrokerNotFoundError, BrokerOperationError

T = TypeVar("T")

_RETRYABLE_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, BrokerNotFoundError):
        return False
    if isinstance(exc, httpx.TimeoutException | httpx.NetworkError):
        return True
    if isinstance(exc, BrokerOperationError):
        if str(exc).startswith("Scorpio request failed:"):
            return True
        for code in _RETRYABLE_STATUS_CODES:
            if f"({code})" in str(exc):
                return True
    return False


async def with_broker_retry(
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 5.0,
) -> T:
    """Run an async broker operation with exponential backoff on transient failures."""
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
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            await asyncio.sleep(delay)

    assert last_error is not None
    raise last_error
