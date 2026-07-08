"""Tests for Scorpio broker retry helpers."""

import httpx
import pytest

from broker.config import ScorpioSettings
from broker.exceptions import BrokerNotFoundError, BrokerOperationError
from broker.retry import with_broker_retry
from broker.service import ping_broker


async def _fast_broker_retry(operation, *, max_attempts=3, base_delay=1.0, max_delay=5.0):
    return await with_broker_retry(
        operation,
        max_attempts=max_attempts,
        base_delay=0.01,
        max_delay=0.05,
    )


@pytest.mark.asyncio
async def test_with_broker_retry_succeeds_on_second_attempt() -> None:
    attempts = 0

    async def flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise httpx.ReadTimeout("read timed out")
        return "ok"

    result = await with_broker_retry(flaky, max_attempts=3, base_delay=0.01)
    assert result == "ok"
    assert attempts == 2


@pytest.mark.asyncio
async def test_with_broker_retry_does_not_retry_not_found() -> None:
    attempts = 0

    async def missing() -> str:
        nonlocal attempts
        attempts += 1
        raise BrokerNotFoundError("entity missing")

    with pytest.raises(BrokerNotFoundError):
        await with_broker_retry(missing, max_attempts=3, base_delay=0.01)

    assert attempts == 1


@pytest.mark.asyncio
async def test_ping_broker_retries_after_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0
    settings = ScorpioSettings.model_construct(
        scorpio_enabled=True,
        scorpio_url="http://scorpio:9090",
        scorpio_timeout=10.0,
    )

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise httpx.ReadTimeout("read timed out")
        return httpx.Response(200, json=[])

    transport = httpx.MockTransport(handler)

    def fake_client(cfg: ScorpioSettings | None = None) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=settings.api_base_url,
            timeout=settings.scorpio_timeout,
            headers={"Accept": "application/ld+json"},
            transport=transport,
        )

    monkeypatch.setattr("broker.service.create_http_client", fake_client)
    monkeypatch.setattr("broker.service.with_broker_retry", _fast_broker_retry)

    await ping_broker(settings)
    assert attempts == 2


@pytest.mark.asyncio
async def test_ping_broker_raises_after_exhausted_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = ScorpioSettings.model_construct(
        scorpio_enabled=True,
        scorpio_url="http://scorpio:9090",
        scorpio_timeout=10.0,
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("read timed out")

    transport = httpx.MockTransport(handler)

    def fake_client(cfg: ScorpioSettings | None = None) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=settings.api_base_url,
            timeout=settings.scorpio_timeout,
            headers={"Accept": "application/ld+json"},
            transport=transport,
        )

    async def two_attempt_retry(operation, *, max_attempts=3, base_delay=1.0, max_delay=5.0):
        return await with_broker_retry(
            operation,
            max_attempts=2,
            base_delay=0.01,
            max_delay=0.05,
        )

    monkeypatch.setattr("broker.service.create_http_client", fake_client)
    monkeypatch.setattr("broker.service.with_broker_retry", two_attempt_retry)

    with pytest.raises(BrokerOperationError, match="read timed out"):
        await ping_broker(settings)
