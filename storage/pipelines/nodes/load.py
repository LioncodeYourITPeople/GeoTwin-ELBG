"""Load nodes — persist entities to Scorpio, TimescaleDB, and Garage."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from broker.exceptions import BrokerOperationError
from broker.historization import record_entity_observation
from broker.retry import with_broker_retry
from broker.service import broker_is_configured, upsert_entity
from files.service import garage_is_configured, upload_object

from pipelines.async_bridge import run_async, run_pipeline_async, run_with_pipeline_session
from pipelines.config import get_pipeline_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LoadResult:
    entity_id: str | None
    scorpio: bool
    timescale: bool
    garage_key: str | None


def _sidecar_key(
    prefix: str,
    *,
    local_id: str,
    timestamp: str | None = None,
) -> str:
    safe_timestamp = (timestamp or datetime.now(UTC).isoformat()).replace(":", "-")
    return f"{prefix.rstrip('/')}/{local_id}/{safe_timestamp}.json"


def _entity_sidecar_key(entity: dict[str, Any], prefix: str) -> str:
    entity_id = entity["id"]
    local_id = entity_id.rsplit(":", maxsplit=1)[-1]
    observed = entity.get("dateObserved", {})
    timestamp = observed.get("value", "unknown") if isinstance(observed, dict) else "unknown"
    return _sidecar_key(prefix, local_id=local_id, timestamp=str(timestamp))


async def _upsert_scorpio_best_effort(entity: dict[str, Any]) -> bool:
    """Upsert to Scorpio with retries; never fail the pipeline on broker errors."""
    if not broker_is_configured():
        return False
    try:
        await with_broker_retry(lambda: upsert_entity(entity), max_attempts=3, base_delay=0.5)
        return True
    except BrokerOperationError as exc:
        logger.warning("Scorpio upsert skipped for %s: %s", entity.get("id"), exc)
        return False


async def _load_entity_async(
    entity: dict[str, Any],
    session: AsyncSession,
    *,
    sidecar_prefix: str,
    write_scorpio: bool = True,
) -> LoadResult:
    entity_id = entity["id"]
    scorpio_loaded = False
    garage_key: str | None = None

    # Timescale first: ML and Observations UI read historized rows, not Scorpio.
    historized = await record_entity_observation(session, entity, source="pipeline")

    if write_scorpio:
        scorpio_loaded = await _upsert_scorpio_best_effort(entity)

    if garage_is_configured():
        key = _entity_sidecar_key(entity, sidecar_prefix)
        payload = json.dumps(entity, indent=2, sort_keys=True).encode("utf-8")
        await upload_object(key, payload, "application/json")
        garage_key = key

    return LoadResult(
        entity_id=entity_id,
        scorpio=scorpio_loaded,
        timescale=historized is not None,
        garage_key=garage_key,
    )


async def _load_sidecar_async(
    payload: dict[str, Any],
    *,
    prefix: str,
    local_id: str,
) -> LoadResult:
    garage_key: str | None = None
    if garage_is_configured():
        key = _sidecar_key(prefix, local_id=local_id)
        body = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
        await upload_object(key, body, "application/json")
        garage_key = key

    return LoadResult(
        entity_id=None,
        scorpio=False,
        timescale=False,
        garage_key=garage_key,
    )


def load_entity(
    entity: dict[str, Any],
    *,
    sidecar_prefix: str,
    write_scorpio: bool = True,
) -> LoadResult:
    """Bonobo load node: historize to Timescale, optionally upsert Scorpio, upload sidecar."""
    settings = get_pipeline_settings()
    if settings.dry_run:
        return LoadResult(
            entity_id=entity["id"],
            scorpio=False,
            timescale=False,
            garage_key=None,
        )
    return run_pipeline_async(
        lambda session: _load_entity_async(
            entity,
            session,
            sidecar_prefix=sidecar_prefix,
            write_scorpio=write_scorpio,
        ),
    )


def load_air_quality_entity(
    entity: dict[str, Any],
    *,
    write_scorpio: bool = True,
) -> LoadResult:
    """Load AirQualityObserved entities from the CAMS pipeline."""
    settings = get_pipeline_settings()
    return load_entity(
        entity,
        sidecar_prefix=settings.cams_sidecar_prefix,
        write_scorpio=write_scorpio,
    )


def load_weather_entity(
    entity: dict[str, Any],
    *,
    write_scorpio: bool = True,
) -> LoadResult:
    """Load WeatherObserved entities from the CAMS pipeline."""
    settings = get_pipeline_settings()
    return load_entity(
        entity,
        sidecar_prefix=settings.cams_weather_sidecar_prefix,
        write_scorpio=write_scorpio,
    )


def load_cams_entity(
    entity: dict[str, Any],
    *,
    write_scorpio: bool = True,
) -> LoadResult:
    """Route CAMS NGSI-LD entities to the correct sidecar prefix."""
    if entity.get("type") == "WeatherObserved":
        return load_weather_entity(entity, write_scorpio=write_scorpio)
    return load_air_quality_entity(entity, write_scorpio=write_scorpio)


def load_eea_entity(
    entity: dict[str, Any],
    *,
    write_scorpio: bool = True,
) -> LoadResult:
    settings = get_pipeline_settings()
    return load_entity(
        entity,
        sidecar_prefix=settings.eea_sidecar_prefix,
        write_scorpio=write_scorpio,
    )


def load_vulnerable_facility_entity(
    entity: dict[str, Any],
    *,
    write_scorpio: bool = True,
) -> LoadResult:
    settings = get_pipeline_settings()
    return load_entity(
        entity,
        sidecar_prefix=settings.municipal_gis_sidecar_prefix,
        write_scorpio=write_scorpio,
    )


def load_sidecar(payload: dict[str, Any], *, prefix: str, local_id: str) -> LoadResult:
    """Bonobo load node: upload a JSON sidecar to Garage (no Scorpio write)."""
    settings = get_pipeline_settings()
    if settings.dry_run:
        return LoadResult(entity_id=None, scorpio=False, timescale=False, garage_key=None)
    return run_pipeline_async(
        lambda _session: _load_sidecar_async(payload, prefix=prefix, local_id=local_id),
    )


def _observation_dedupe_key(entity: dict[str, Any]) -> tuple[str, str]:
    """Stable key matching Timescale uniqueness ``(entity_id, observed_at)``."""
    from broker.historization import _parse_observed_at

    entity_id = str(entity.get("id") or "")
    observed = _parse_observed_at(entity).isoformat()
    return entity_id, observed


def _dedupe_entities_by_observation(
    entities: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep the last entity for each ``(entity_id, observed_at)`` in a batch."""
    unique: dict[tuple[str, str], dict[str, Any]] = {}
    for entity in entities:
        unique[_observation_dedupe_key(entity)] = entity
    return list(unique.values())


async def load_history_entities_async(
    entities: list[dict[str, Any]],
    *,
    sidecar_prefix: str,
    write_scorpio_latest: bool = True,
    replace_existing: bool = True,
) -> int:
    """Bulk-historize entities in one DB session; optionally mirror latest to Scorpio.

    Historical backfill creates many timestamped observations. Writing each to
    Scorpio exhausts the broker; Timescale + Garage hold the series for ML /
    Observations.

    By default ``replace_existing=True`` so re-running backfill refreshes payloads.
    Returns the number of rows inserted or updated.
    """
    if not entities:
        return 0

    settings = get_pipeline_settings()
    if settings.dry_run:
        return 0

    entities = _dedupe_entities_by_observation(entities)

    async def _run(session: AsyncSession) -> int:
        loaded = 0
        for entity in entities:
            written = await record_entity_observation(
                session,
                entity,
                source="pipeline",
                replace_existing=replace_existing,
            )
            if garage_is_configured():
                key = _entity_sidecar_key(entity, sidecar_prefix)
                payload = json.dumps(entity, indent=2, sort_keys=True).encode("utf-8")
                await upload_object(key, payload, "application/json")
            if written is not None:
                loaded += 1

        if write_scorpio_latest and broker_is_configured():
            # One Scorpio upsert per pilot: keep the most recent observation as current state.
            latest_by_pilot: dict[str, dict[str, Any]] = {}
            for entity in entities:
                pilot = (
                    (entity.get("pilotCase") or {}).get("value")
                    if isinstance(entity.get("pilotCase"), dict)
                    else None
                )
                key = str(pilot or entity["id"])
                latest_by_pilot[key] = entity
            for entity in latest_by_pilot.values():
                await _upsert_scorpio_best_effort(entity)

        return loaded

    return await run_with_pipeline_session(_run)


def load_history_entities(
    entities: list[dict[str, Any]],
    *,
    sidecar_prefix: str,
    write_scorpio_latest: bool = True,
    replace_existing: bool = True,
) -> int:
    """Sync wrapper for historical bulk loads."""
    return run_async(
        load_history_entities_async(
            entities,
            sidecar_prefix=sidecar_prefix,
            write_scorpio_latest=write_scorpio_latest,
            replace_existing=replace_existing,
        ),
    )
