"""Tests for historical ingestion backfill."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from pipelines.backfill.config import BackfillConfig
from pipelines.backfill.slots import iter_cams_slots


def test_backfill_config_rejects_inverted_range() -> None:
    now = datetime.now(UTC)
    with pytest.raises(ValueError, match="until"):
        BackfillConfig.from_cli(until=now, end=now - timedelta(days=1))


def test_backfill_config_normalizes_all_sources() -> None:
    config = BackfillConfig.from_cli(sources=("all",))
    assert config.normalized_sources() == ("cams", "cams-weather", "static", "sentinel")


def test_backfill_config_default_cams_timeout() -> None:
    config = BackfillConfig.from_cli()
    assert config.cams_poll_timeout == 3600.0
    assert config.cams_poll_interval == 15.0
    assert config.cams_slot_retries == 3


def test_backfill_cams_retries_transient_timeouts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    from pathlib import Path

    from pipelines.backfill.cams import backfill_cams

    attempts = {"count": 0}

    def _flaky_slot(date: str, slot_time: str, config: BackfillConfig) -> int:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("CAMS task abc timed out after 3600s")
        return 2

    monkeypatch.setattr("pipelines.backfill.cams.cams_is_configured", lambda: True)
    monkeypatch.setattr("pipelines.backfill.cams._load_air_quality_slot", _flaky_slot)
    monkeypatch.setattr(
        "pipelines.backfill.cams.checkpoint_path",
        lambda name="backfill.json": Path(tmp_path / "backfill.json"),
    )
    monkeypatch.setattr("pipelines.backfill.cams.time.sleep", lambda _seconds: None)
    monkeypatch.setattr(
        "pipelines.backfill.cams._latest_available_forecast_slot",
        lambda now=None: datetime.now(UTC) + timedelta(days=1),
    )

    now = datetime.now(UTC)
    config = BackfillConfig.from_cli(
        until=now - timedelta(hours=12),
        end=now,
        sources=("cams",),
        resume=False,
        cams_request_delay_seconds=0.0,
        cams_slot_retries=2,
    )
    result = backfill_cams(config)
    assert result.slots_loaded == 1
    assert attempts["count"] == 2


def test_iter_cams_slots_yields_twelve_hour_cycles() -> None:
    start = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    end = datetime(2024, 1, 1, 23, 59, tzinfo=UTC)
    slots = list(iter_cams_slots(start, end, step_hours=12))
    assert len(slots) == 2
    assert slots[0][1:] == ("2024-01-01", "00:00")
    assert slots[1][1:] == ("2024-01-01", "12:00")


def test_backfill_cams_live_mode_loads_entities(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    from pathlib import Path

    from pipelines.backfill.cams import backfill_cams

    loaded: list[object] = []
    checkpoint_file = tmp_path / "backfill.json"  # type: ignore[operator]

    def _capture_slot(date: str, slot_time: str, config: BackfillConfig) -> int:
        loaded.append({"date": date, "time": slot_time})
        return 2

    monkeypatch.setattr("pipelines.backfill.cams.cams_is_configured", lambda: True)
    monkeypatch.setattr("pipelines.backfill.cams._load_air_quality_slot", _capture_slot)
    monkeypatch.setattr(
        "pipelines.backfill.cams.checkpoint_path",
        lambda name="backfill.json": Path(checkpoint_file),
    )
    monkeypatch.setattr("pipelines.backfill.cams.time.sleep", lambda _seconds: None)
    monkeypatch.setattr(
        "pipelines.backfill.cams._latest_available_forecast_slot",
        lambda now=None: datetime.now(UTC) + timedelta(days=1),
    )

    now = datetime.now(UTC)
    config = BackfillConfig.from_cli(
        until=now - timedelta(hours=12),
        end=now,
        sources=("cams",),
        resume=False,
        cams_request_delay_seconds=0.0,
    )
    result = backfill_cams(config)
    assert result.slots_loaded >= 1
    assert result.entities_loaded >= 1
    assert len(loaded) >= 1


def test_backfill_cams_weather_uses_separate_checkpoint(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    from pathlib import Path

    from pipelines.backfill.cams import backfill_cams_weather
    from pipelines.backfill.checkpoint import BackfillCheckpoint

    checkpoint_file = tmp_path / "backfill.json"

    monkeypatch.setattr("pipelines.backfill.cams.cams_is_configured", lambda: True)
    monkeypatch.setattr(
        "pipelines.backfill.cams._load_weather_slot",
        lambda date, slot_time, config: 1,
    )
    monkeypatch.setattr(
        "pipelines.backfill.cams.checkpoint_path",
        lambda name="backfill.json": Path(checkpoint_file),
    )
    monkeypatch.setattr("pipelines.backfill.cams.time.sleep", lambda _seconds: None)
    monkeypatch.setattr(
        "pipelines.backfill.cams._latest_available_forecast_slot",
        lambda now=None: datetime.now(UTC) + timedelta(days=1),
    )

    now = datetime.now(UTC)
    config = BackfillConfig.from_cli(
        until=now - timedelta(hours=12),
        end=now,
        sources=("cams-weather",),
        resume=False,
        cams_request_delay_seconds=0.0,
    )
    result = backfill_cams_weather(config)
    assert result.slots_loaded >= 1

    weather_checkpoint = BackfillCheckpoint.load(Path(checkpoint_file), "cams_weather")
    assert weather_checkpoint.last_completed_at is not None
    aq_checkpoint = BackfillCheckpoint.load(Path(checkpoint_file), "cams")
    assert aq_checkpoint.last_completed_at is None


def test_backfill_cams_does_not_shadow_time_module(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    from pathlib import Path

    import time as time_module

    from pipelines.backfill.cams import backfill_cams

    sleeps: list[float] = []
    monkeypatch.setattr(time_module, "sleep", sleeps.append)
    monkeypatch.setattr("pipelines.backfill.cams.cams_is_configured", lambda: True)
    monkeypatch.setattr(
        "pipelines.backfill.cams.checkpoint_path",
        lambda name="backfill.json": Path(tmp_path / "backfill.json"),
    )
    monkeypatch.setattr(
        "pipelines.backfill.cams._load_air_quality_slot",
        lambda date, slot_time, config: 1,
    )
    monkeypatch.setattr(
        "pipelines.backfill.cams._latest_available_forecast_slot",
        lambda now=None: datetime.now(UTC) + timedelta(days=1),
    )

    now = datetime.now(UTC)
    config = BackfillConfig.from_cli(
        until=now - timedelta(hours=24),
        end=now,
        sources=("cams",),
        resume=False,
        cams_request_delay_seconds=0.01,
    )

    result = backfill_cams(config)
    assert result.slots_loaded >= 1
    assert len(sleeps) >= 1


def test_backfill_air_quality_slot_fetches_observations_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock

    from pipelines.backfill.cams import _load_air_quality_slot
    from pipelines.backfill.config import BackfillConfig

    mock_fetch = AsyncMock(return_value=[])
    monkeypatch.setattr("pipelines.backfill.cams.fetch_pilot_observations", mock_fetch)
    monkeypatch.setattr(
        "pipelines.backfill.cams.fetch_pilot_meteorology",
        AsyncMock(side_effect=AssertionError("weather must not run in AQ slot")),
    )

    config = BackfillConfig.from_cli()
    _load_air_quality_slot("2024-01-01", "12:00", config)

    mock_fetch.assert_awaited_once()
    assert mock_fetch.await_args.kwargs["date"] == "2024-01-01"
    assert mock_fetch.await_args.kwargs["time"] == "12:00"


def test_backfill_weather_slot_fetches_meteorology_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock

    from pipelines.backfill.cams import _load_weather_slot
    from pipelines.backfill.config import BackfillConfig

    mock_met = AsyncMock(return_value=[])
    monkeypatch.setattr("pipelines.backfill.cams.fetch_pilot_meteorology", mock_met)
    monkeypatch.setattr(
        "pipelines.backfill.cams.fetch_pilot_observations",
        AsyncMock(side_effect=AssertionError("AQ must not run in weather slot")),
    )

    config = BackfillConfig.from_cli()
    _load_weather_slot("2024-01-01", "12:00", config)

    mock_met.assert_awaited_once()
    assert mock_met.await_args.kwargs["date"] == "2024-01-01"
    assert mock_met.await_args.kwargs["time"] == "12:00"


def test_backfill_cams_skips_unpublished_future_slots(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    from pathlib import Path

    from pipelines.backfill.cams import backfill_cams

    requested: list[str] = []

    def _record_slot(date: str, slot_time: str, config: BackfillConfig) -> int:
        requested.append(f"{date} {slot_time}")
        return 1

    monkeypatch.setattr("pipelines.backfill.cams.cams_is_configured", lambda: True)
    monkeypatch.setattr("pipelines.backfill.cams._load_air_quality_slot", _record_slot)
    monkeypatch.setattr(
        "pipelines.backfill.cams.checkpoint_path",
        lambda name="backfill.json": Path(tmp_path / "backfill.json"),
    )
    monkeypatch.setattr("pipelines.backfill.cams.time.sleep", lambda _seconds: None)

    now = datetime.now(UTC)
    # Latest published forecast is a full day before `end`, so the most recent
    # slots must be skipped rather than sent to ADS.
    latest_available = (now - timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0,
    )
    monkeypatch.setattr(
        "pipelines.backfill.cams._latest_available_forecast_slot",
        lambda _now=None: latest_available,
    )

    config = BackfillConfig.from_cli(
        until=now - timedelta(days=3),
        end=now,
        sources=("cams",),
        resume=False,
        cams_request_delay_seconds=0.0,
    )
    result = backfill_cams(config)

    assert result.slots_skipped >= 1
    assert result.slots_loaded == len(requested)
    for slot in requested:
        slot_date = datetime.fromisoformat(slot.split(" ")[0]).replace(tzinfo=UTC)
        assert slot_date <= latest_available
