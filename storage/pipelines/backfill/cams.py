"""Historical CAMS ingestion for model training backfill."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from pipelines.async_bridge import run_async
from pipelines.backfill.checkpoint import BackfillCheckpoint, checkpoint_path
from pipelines.backfill.config import BackfillConfig
from pipelines.backfill.slots import iter_cams_slots
from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract import (
    _meteorology_row_to_reading,
    _observation_to_reading,
    mock_cams_readings,
    mock_cams_weather_readings,
)
from pipelines.nodes.load import load_cams_entity
from pipelines.nodes.transform import transform_cams_reading, transform_cams_weather_reading
from sources.cams import cams_is_configured
from sources.cams.models import build_pilot_meteorology_request, build_pilot_pollutant_requests
from sources.cams.service import fetch_pilot_meteorology, fetch_pilot_observations

logger = logging.getLogger(__name__)


def _is_transient_cams_error(exc: BaseException) -> bool:
    message = str(exc).lower()
    return "timed out" in message or "timeout" in message


@dataclass(frozen=True)
class CamsBackfillResult:
    slots_attempted: int
    slots_loaded: int
    slots_failed: int
    entities_loaded: int


def _load_readings_at(observed_at: datetime) -> int:
    loaded = 0
    for reading in mock_cams_readings():
        entity = transform_cams_reading(replace(reading, observed_at=observed_at))
        load_cams_entity(entity)
        loaded += 1
    for reading in mock_cams_weather_readings():
        entity = transform_cams_weather_reading(replace(reading, observed_at=observed_at))
        load_cams_entity(entity)
        loaded += 1
    return loaded


def _load_live_slot(date: str, slot_time: str, config: BackfillConfig) -> int:
    loaded = 0

    for retrieve_request in build_pilot_pollutant_requests(date=date, time=slot_time):
        observations = run_async(
            fetch_pilot_observations(
                request=retrieve_request,
                poll_interval=config.cams_poll_interval,
                timeout=config.cams_poll_timeout,
            ),
        )
        for observation in observations:
            entity = transform_cams_reading(_observation_to_reading(observation))
            load_cams_entity(entity)
            loaded += 1

    met_request = build_pilot_meteorology_request(date=date, time=slot_time)
    rows = run_async(
        fetch_pilot_meteorology(
            request=met_request,
            poll_interval=config.cams_poll_interval,
            timeout=config.cams_poll_timeout,
        ),
    )
    for row in rows:
        reading = _meteorology_row_to_reading(row)
        if reading is None:
            continue
        entity = transform_cams_weather_reading(reading)
        load_cams_entity(entity)
        loaded += 1

    return loaded


def _load_slot_with_retries(
    config: BackfillConfig,
    *,
    observed_at: datetime,
    date: str,
    slot_time: str,
    use_mock: bool,
) -> int:
    last_error: BaseException | None = None
    attempts = max(1, config.cams_slot_retries)

    for attempt in range(1, attempts + 1):
        try:
            if use_mock:
                return _load_readings_at(observed_at)
            return _load_live_slot(date, slot_time, config)
        except Exception as exc:
            last_error = exc
            if attempt >= attempts or not _is_transient_cams_error(exc):
                raise
            delay = config.cams_request_delay_seconds * attempt
            logger.warning(
                "CAMS backfill transient failure for %s %s (attempt %d/%d): %s; "
                "retrying in %.1fs",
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


def backfill_cams(config: BackfillConfig) -> CamsBackfillResult:
    settings = get_pipeline_settings()
    use_mock = settings.cams_use_mock or not cams_is_configured()
    checkpoint = BackfillCheckpoint.load(checkpoint_path(), "cams")
    resume_from: datetime | None = None
    if config.resume and checkpoint.last_completed_at:
        resume_from = datetime.fromisoformat(checkpoint.last_completed_at)
        if resume_from.tzinfo is None:
            resume_from = resume_from.replace(tzinfo=UTC)

    slots_attempted = 0
    slots_loaded = 0
    slots_failed = 0
    entities_loaded = 0

    for observed_at, date, slot_time in iter_cams_slots(
        config.until,
        config.end,
        step_hours=config.cams_slot_hours,
    ):
        if resume_from is not None and observed_at <= resume_from:
            continue

        slots_attempted += 1
        try:
            loaded = _load_slot_with_retries(
                config,
                observed_at=observed_at,
                date=date,
                slot_time=slot_time,
                use_mock=use_mock,
            )
            entities_loaded += loaded
            slots_loaded += 1
            checkpoint.last_completed_at = observed_at.isoformat()
            checkpoint.slots_completed += 1
            checkpoint.save(checkpoint_path())
            logger.info(
                "CAMS backfill slot %s %s loaded %s entities",
                date,
                slot_time,
                loaded,
            )
        except Exception:
            slots_failed += 1
            checkpoint.slots_failed += 1
            checkpoint.save(checkpoint_path())
            logger.exception("CAMS backfill failed for %s %s", date, slot_time)

        if not use_mock and config.cams_request_delay_seconds > 0:
            time.sleep(config.cams_request_delay_seconds)

    return CamsBackfillResult(
        slots_attempted=slots_attempted,
        slots_loaded=slots_loaded,
        slots_failed=slots_failed,
        entities_loaded=entities_loaded,
    )
