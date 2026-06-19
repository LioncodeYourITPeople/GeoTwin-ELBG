"""Tests for HTTP retry helpers."""

import pytest

from sources.exceptions import SourceNotFoundError, SourceOperationError
from sources.retry import with_retry


@pytest.mark.asyncio
async def test_with_retry_succeeds_on_second_attempt() -> None:
    attempts = 0

    async def flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise SourceOperationError("Eurostat request failed (503): unavailable")
        return "ok"

    result = await with_retry(flaky, max_attempts=3, base_delay=0.01)
    assert result == "ok"
    assert attempts == 2


@pytest.mark.asyncio
async def test_with_retry_does_not_retry_not_found() -> None:
    attempts = 0

    async def missing() -> str:
        nonlocal attempts
        attempts += 1
        raise SourceNotFoundError("resource missing")

    with pytest.raises(SourceNotFoundError):
        await with_retry(missing, max_attempts=3, base_delay=0.01)

    assert attempts == 1
