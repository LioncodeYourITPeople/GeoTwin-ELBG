"""Historical CAMS ingestion for model training backfill.

Air quality and weather are independent streams with separate ADS fetches,
checkpoints, and source ids (``cams`` / ``cams-weather``).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from pipelines.async_bridge import run_async
from pipelines.backfill.checkpoint import BackfillCheckpoint, checkpoint_path
from pipelines.backfill.config import BackfillConfig
from pipelines.backfill.slots import iter_cams_slots
from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract import (
    _meteorology_row_to_reading,
    _observation_to_reading,
)
from pipelines.nodes.load import load_history_entities
from pipelines.nodes.transform import transform_cams_reading, transform_cams_weather_reading
from sources.cams import cams_is_configured
from sources.cams.models import resolve_cams_forecast_slot
from sources.cams.service import fetch_pilot_meteorology, fetch_pilot_observations

logger = logging.getLogger(__name__)

SlotLoader = Callable[[str, str, BackfillConfig], int]


def _latest_available_forecast_slot(now: datetime | None = None) -> datetime:
    """Latest CAMS forecast init (UTC) that ADS has published.

    Slots after this (today/future) are rejected by ADS with a
    "not a valid combination" 400, so backfill skips them.
    """
    date_iso, time_str = resolve_cams_forecast_slot(now)
    hour = int(time_str.split(":", 1)[0])
    return datetime.fromisoformat(date_iso).replace(
        hour=hour,
        minute=0,
        second=0,
        microsecond=0,
        tzinfo=UTC,
    )


def _is_transient_cams_error(exc: BaseException) -> bool:
    message = str(exc).lower()
    return "timed out" in message or "timeout" in message


@dataclass(frozen=True)
class CamsBackfillResult:
    slots_attempted: int
    slots_loaded: int
    slots_failed: int
    entities_loaded: int
    slots_skipped: int = 0


def _load_air_quality_slot(date: str, slot_time: str, config: BackfillConfig) -> int:
    settings = get_pipeline_settings()
    observations = run_async(
        fetch_pilot_observations(
            date=date,
            time=slot_time,
            poll_interval=config.cams_poll_interval,
            timeout=config.cams_poll_timeout,
        ),
    )
    entities = [
        transform_cams_reading(_observation_to_reading(observation))
        for observation in observations
    ]
    if not entities:
        return 0
    return load_history_entities(
        entities,
        sidecar_prefix=settings.cams_sidecar_prefix,
        write_scorpio_latest=True,
        replace_existing=True,
    )


def _load_weather_slot(date: str, slot_time: str, config: BackfillConfig) -> int:
    settings = get_pipeline_settings()
    rows = run_async(
        fetch_pilot_meteorology(
            date=date,
            time=slot_time,
            poll_interval=config.cams_poll_interval,
            timeout=config.cams_poll_timeout,
        ),
    )
    entities = []
    for row in rows:
        reading = _meteorology_row_to_reading(row)
        if reading is None:
            continue
        entities.append(transform_cams_weather_reading(reading))
    if rows and not entities:
        logger.warning(
            "CAMS meteorology slot %s %s returned %d row(s) but none were usable "
            "(missing temperature, humidity, or wind)",
            date,
            slot_time,
            len(rows),
        )
    if not entities:
        return 0
    return load_history_entities(
        entities,
        sidecar_prefix=settings.cams_weather_sidecar_prefix,
        write_scorpio_latest=True,
        replace_existing=True,
    )


def _load_slot_with_retries(
    config: BackfillConfig,
    *,
    date: str,
    slot_time: str,
    load_fn: SlotLoader,
    label: str,
) -> int:
    last_error: BaseException | None = None
    attempts = max(1, config.cams_slot_retries)

    for attempt in range(1, attempts + 1):
        try:
            return load_fn(date, slot_time, config)
        except Exception as exc:
            last_error = exc
            if attempt >= attempts or not _is_transient_cams_error(exc):
                raise
            delay = config.cams_request_delay_seconds * attempt
            logger.warning(
                "%s backfill transient failure for %s %s (attempt %d/%d): %s; "
                "retrying in %.1fs",
                label,
                date,
                slot_time,
                attempt,
                attempts,
                exc,
                delay,
            )
            time.sleep(delay)

    assert last_error is not None
    raise last_error


def _backfill_cams_stream(
    config: BackfillConfig,
    *,
    checkpoint_source: str,
    load_fn: SlotLoader,
    label: str,
) -> CamsBackfillResult:
    if not cams_is_configured():
        raise RuntimeError(
            "CAMS ADS client is not configured (set CAMS_API_KEY)",
        )

    checkpoint = BackfillCheckpoint.load(checkpoint_path(), checkpoint_source)
    resume_from: datetime | None = None
    if config.resume and checkpoint.last_completed_at:
        resume_from = datetime.fromisoformat(checkpoint.last_completed_at)
        if resume_from.tzinfo is None:
            resume_from = resume_from.replace(tzinfo=UTC)

    slots_attempted = 0
    slots_loaded = 0
    slots_failed = 0
    slots_skipped = 0
    entities_loaded = 0

    latest_available = _latest_available_forecast_slot()

    for observed_at, date, slot_time in iter_cams_slots(
        config.until,
        config.end,
        step_hours=config.cams_slot_hours,
    ):
        if resume_from is not None and observed_at <= resume_from:
            continue

        if observed_at > latest_available:
            slots_skipped += 1
            logger.info(
                "Skipping %s backfill slot %s %s: forecast not published yet "
                "(latest available %s)",
                label,
                date,
                slot_time,
                latest_available.isoformat(),
            )
            continue

        slots_attempted += 1
        try:
            loaded = _load_slot_with_retries(
                config,
                date=date,
                slot_time=slot_time,
                load_fn=load_fn,
                label=label,
            )
            entities_loaded += loaded
            slots_loaded += 1
            checkpoint.last_completed_at = observed_at.isoformat()
            checkpoint.slots_completed += 1
            checkpoint.save(checkpoint_path())
            logger.info(
                "%s backfill slot %s %s loaded %s entities",
                label,
                date,
                slot_time,
                loaded,
            )
        except Exception:
            slots_failed += 1
            checkpoint.slots_failed += 1
            checkpoint.save(checkpoint_path())
            logger.exception("%s backfill failed for %s %s", label, date, slot_time)

        if config.cams_request_delay_seconds > 0:
            time.sleep(config.cams_request_delay_seconds)

    return CamsBackfillResult(
        slots_attempted=slots_attempted,
        slots_loaded=slots_loaded,
        slots_failed=slots_failed,
        entities_loaded=entities_loaded,
        slots_skipped=slots_skipped,
    )


def backfill_cams(config: BackfillConfig) -> CamsBackfillResult:
    """Backfill CAMS air-quality observations only."""
    return _backfill_cams_stream(
        config,
        checkpoint_source="cams",
        load_fn=_load_air_quality_slot,
        label="CAMS air-quality",
    )


def backfill_cams_weather(config: BackfillConfig) -> CamsBackfillResult:
    """Backfill CAMS meteorology observations only."""
    return _backfill_cams_stream(
        config,
        checkpoint_source="cams_weather",
        load_fn=_load_weather_slot,
        label="CAMS weather",
    )
