"""Load nodes — persist entities to Scorpio, TimescaleDB, and Garage."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from broker.historization import record_entity_observation
from broker.service import broker_is_configured, upsert_entity
from files.service import garage_is_configured, upload_object

from pipelines.async_bridge import run_pipeline_async
from pipelines.config import get_pipeline_settings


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


async def _load_entity_async(
    entity: dict[str, Any],
    session: AsyncSession,
    *,
    sidecar_prefix: str,
) -> LoadResult:
    entity_id = entity["id"]
    scorpio_loaded = False
    timescale_loaded = False
    garage_key: str | None = None

    if broker_is_configured():
        await upsert_entity(entity)
        scorpio_loaded = True

    await record_entity_observation(session, entity, source="pipeline")
    timescale_loaded = True

    if garage_is_configured():
        key = _entity_sidecar_key(entity, sidecar_prefix)
        payload = json.dumps(entity, indent=2, sort_keys=True).encode("utf-8")
        await upload_object(key, payload, "application/json")
        garage_key = key

    return LoadResult(
        entity_id=entity_id,
        scorpio=scorpio_loaded,
        timescale=timescale_loaded,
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


def load_entity(entity: dict[str, Any], *, sidecar_prefix: str) -> LoadResult:
    """Bonobo load node: upsert NGSI-LD entity to Scorpio, historize, upload sidecar."""
    settings = get_pipeline_settings()
    if settings.dry_run:
        return LoadResult(
            entity_id=entity["id"],
            scorpio=False,
            timescale=False,
            garage_key=None,
        )
    return run_pipeline_async(
        lambda session: _load_entity_async(entity, session, sidecar_prefix=sidecar_prefix),
    )


def load_air_quality_entity(entity: dict[str, Any]) -> LoadResult:
    """Load AirQualityObserved entities from the CAMS pipeline."""
    settings = get_pipeline_settings()
    return load_entity(entity, sidecar_prefix=settings.cams_sidecar_prefix)


def load_weather_entity(entity: dict[str, Any]) -> LoadResult:
    """Load WeatherObserved entities from the CAMS pipeline."""
    settings = get_pipeline_settings()
    return load_entity(entity, sidecar_prefix=settings.cams_weather_sidecar_prefix)


def load_cams_entity(entity: dict[str, Any]) -> LoadResult:
    """Route CAMS NGSI-LD entities to the correct sidecar prefix."""
    if entity.get("type") == "WeatherObserved":
        return load_weather_entity(entity)
    return load_air_quality_entity(entity)


def load_eea_entity(entity: dict[str, Any]) -> LoadResult:
    settings = get_pipeline_settings()
    return load_entity(entity, sidecar_prefix=settings.eea_sidecar_prefix)


def load_vulnerable_facility_entity(entity: dict[str, Any]) -> LoadResult:
    settings = get_pipeline_settings()
    return load_entity(entity, sidecar_prefix=settings.municipal_gis_sidecar_prefix)


def load_sidecar(payload: dict[str, Any], *, prefix: str, local_id: str) -> LoadResult:
    """Bonobo load node: upload a JSON sidecar to Garage (no Scorpio write)."""
    settings = get_pipeline_settings()
    if settings.dry_run:
        return LoadResult(entity_id=None, scorpio=False, timescale=False, garage_key=None)
    return run_pipeline_async(
        lambda _session: _load_sidecar_async(payload, prefix=prefix, local_id=local_id),
    )
