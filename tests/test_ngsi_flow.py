from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from broker.config import get_broker_settings
from broker.flow import _step_error_detail, run_data_flow_test


@pytest.mark.asyncio
async def test_run_data_flow_test_skipped_when_broker_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SCORPIO_ENABLED", "false")
    get_broker_settings.cache_clear()

    session = AsyncMock()
    report = await run_data_flow_test(session)

    get_broker_settings.cache_clear()

    assert report.overall == "skipped"
    assert report.steps[0].step == "broker_configured"
    session.commit.assert_not_called()


@pytest.mark.asyncio
async def test_run_data_flow_test_with_mocked_broker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SCORPIO_ENABLED", "true")
    get_broker_settings.cache_clear()

    async def fake_ping() -> None:
        return None

    async def fake_seed() -> int:
        return 6

    async def fake_subs() -> int:
        return 3

    async def fake_publish() -> str:
        return "updated"

    async def fake_query() -> str:
        return "Found 2 AirQualityObserved entity(ies) in Scorpio"

    async def fake_count(*_args, **_kwargs) -> int:
        return 0

    async def fake_record(*_args, **_kwargs) -> MagicMock:
        return MagicMock()

    monkeypatch.setattr("broker.flow.ping_broker", fake_ping)
    monkeypatch.setattr("broker.flow.seed_demo_entities", fake_seed)
    monkeypatch.setattr("broker.flow.register_geotwin_subscriptions", fake_subs)
    monkeypatch.setattr("broker.flow.publish_sample_update", fake_publish)
    monkeypatch.setattr("broker.flow._count_air_quality_entities", fake_query)
    monkeypatch.setattr("broker.flow.count_observations_since", fake_count)
    monkeypatch.setattr("broker.flow.record_entity_observation", fake_record)

    session = AsyncMock()
    report = await run_data_flow_test(session)

    get_broker_settings.cache_clear()

    assert report.overall == "passed"
    assert report.entities_seeded == 6
    assert report.subscriptions_registered == 3
    assert any(
        step.step == "historize_timescale" and step.status == "ok"
        for step in report.steps
    )


def test_step_error_detail_uses_exception_type_when_message_empty() -> None:
    assert _step_error_detail(httpx.ReadTimeout("read timed out")) == "read timed out"
    assert _step_error_detail(httpx.ReadTimeout("")) == "ReadTimeout"
