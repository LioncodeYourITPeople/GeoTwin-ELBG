"""Tests for idempotent NGSI observation historization / backfill loads."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from broker.historization import _parse_observed_at, record_entity_observation
from pipelines.nodes.load import (
    _dedupe_entities_by_observation,
    load_history_entities_async,
)


def _aq_entity(*, local_suffix: str, observed: str) -> dict:
    return {
        "id": f"urn:ngsi-ld:AirQualityObserved:GeoTwin:local:{local_suffix}",
        "type": "AirQualityObserved",
        "dateObserved": {"type": "Property", "value": observed},
        "pilotCase": {"type": "Property", "value": "nestos"},
        "pm25": {"type": "Property", "value": 12.5, "unitCode": "GQ"},
    }


def test_dedupe_entities_keeps_last_per_entity_observed_at() -> None:
    first = _aq_entity(local_suffix="nestos-aq-001", observed="2026-01-01T00:00:00Z")
    first["pm25"]["value"] = 1.0
    second = _aq_entity(local_suffix="nestos-aq-001", observed="2026-01-01T00:00:00Z")
    second["pm25"]["value"] = 9.0
    other = _aq_entity(local_suffix="sandanski-aq-001", observed="2026-01-01T00:00:00Z")

    deduped = _dedupe_entities_by_observation([first, other, second])
    assert len(deduped) == 2
    by_id = {entity["id"]: entity for entity in deduped}
    assert by_id[first["id"]]["pm25"]["value"] == 9.0
    assert other["id"] in by_id


def test_parse_observed_at_from_date_observed() -> None:
    entity = _aq_entity(local_suffix="x", observed="2026-03-15T12:30:00Z")
    assert _parse_observed_at(entity) == datetime(2026, 3, 15, 12, 30, tzinfo=UTC)


@pytest.mark.asyncio
async def test_record_entity_observation_returns_none_on_conflict() -> None:
    session = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    entity = _aq_entity(
        local_suffix="nestos-aq-001",
        observed="2026-01-01T06:00:00Z",
    )
    row = await record_entity_observation(session, entity, source="pipeline")
    assert row is None
    session.execute.assert_awaited_once()
    session.commit.assert_awaited_once()
    stmt = session.execute.await_args.args[0]
    assert "Insert" in type(stmt).__name__


@pytest.mark.asyncio
async def test_record_entity_observation_replace_existing_updates() -> None:
    session = AsyncMock()
    fake_row = MagicMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = fake_row
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    entity = _aq_entity(
        local_suffix="nestos-aq-001",
        observed="2026-01-01T06:00:00Z",
    )
    row = await record_entity_observation(
        session,
        entity,
        source="pipeline",
        replace_existing=True,
    )
    assert row is fake_row
    stmt = session.execute.await_args.args[0]
    compiled = str(stmt.compile(compile_kwargs={"literal_binds": False})).upper()
    assert "DO UPDATE" in compiled or "ON CONFLICT" in compiled


@pytest.mark.asyncio
async def test_record_entity_observation_returns_row_when_inserted() -> None:
    session = AsyncMock()
    fake_row = MagicMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = fake_row
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    entity = _aq_entity(
        local_suffix="sandanski-aq-001",
        observed="2026-01-02T00:00:00Z",
    )
    row = await record_entity_observation(session, entity, source="pipeline")
    assert row is fake_row


@pytest.mark.asyncio
async def test_load_history_entities_counts_writes_with_replace() -> None:
    entities = [
        _aq_entity(local_suffix="nestos-aq-001", observed="2026-01-01T00:00:00Z"),
        _aq_entity(local_suffix="nestos-aq-001", observed="2026-01-01T00:00:00Z"),
        _aq_entity(local_suffix="sandanski-aq-001", observed="2026-01-01T00:00:00Z"),
    ]

    call_count = {"n": 0}
    replace_flags: list[bool] = []

    async def counting_record(session, entity, *, source="notification", replace_existing=False):
        del session, entity, source
        call_count["n"] += 1
        replace_flags.append(replace_existing)
        return MagicMock()

    with (
        patch("pipelines.nodes.load.get_pipeline_settings") as mock_settings,
        patch("pipelines.nodes.load.garage_is_configured", return_value=False),
        patch("pipelines.nodes.load.broker_is_configured", return_value=False),
        patch("pipelines.nodes.load.record_entity_observation", new=counting_record),
        patch(
            "pipelines.nodes.load.run_with_pipeline_session",
            new=lambda callback: callback(AsyncMock()),
        ),
    ):
        mock_settings.return_value.dry_run = False
        loaded = await load_history_entities_async(
            entities,
            sidecar_prefix="pipelines/cams",
            write_scorpio_latest=False,
        )

    assert call_count["n"] == 2  # batch-deduped before insert
    assert loaded == 2
    assert replace_flags == [True, True]


def test_sentinel_load_readings_skips_known_ids() -> None:
    from broker.extensions import CountryCode, PilotCase
    from pipelines.backfill.sentinel import _load_readings
    from pipelines.nodes.extract_sentinel import SentinelCatalogReading

    def _reading(item_id: str) -> SentinelCatalogReading:
        return SentinelCatalogReading(
            collection="sentinel-2-l2a",
            item_id=item_id,
            municipality="Nestos-Sandanski",
            pilot_case=PilotCase.NESTOS,
            country_code=CountryCode.GR,
            datetime="2026-01-01T00:00:00Z",
            bbox=[24.0, 40.7, 24.5, 41.0],
            asset_hrefs={},
            properties={},
        )

    known = {"S2A-known"}
    with (
        patch("pipelines.backfill.sentinel.get_pipeline_settings") as mock_settings,
        patch("pipelines.backfill.sentinel.load_sidecar") as mock_load,
        patch(
            "pipelines.backfill.sentinel.transform_sentinel_catalog_item",
            return_value={},
        ),
    ):
        mock_settings.return_value.sentinel_sidecar_prefix = "pipelines/sentinel"
        loaded, skipped = _load_readings(
            [_reading("S2A-known"), _reading("S2A-new")],
            known_ids=known,
        )

    assert loaded == 1
    assert skipped == 1
    assert "S2A-new" in known
    mock_load.assert_called_once()
