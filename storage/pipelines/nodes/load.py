"""Load nodes — persist entities to Scorpio, TimescaleDB, and Garage."""

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from broker.historization import record_entity_observation
from broker.service import broker_is_configured, upsert_entity
from files.service import garage_is_configured, upload_object

from pipelines.async_bridge import run_pipeline_async
from pipelines.config import get_pipeline_settings


@dataclass(frozen=True)
class LoadResult:
    entity_id: str
    scorpio: bool
    timescale: bool
    garage_key: str | None


def _sidecar_key(entity: dict[str, Any], prefix: str) -> str:
    entity_id = entity["id"]
    local_id = entity_id.rsplit(":", maxsplit=1)[-1]
    observed = entity.get("dateObserved", {})
    timestamp = observed.get("value", "unknown") if isinstance(observed, dict) else "unknown"
    safe_timestamp = str(timestamp).replace(":", "-")
    return f"{prefix.rstrip('/')}/{local_id}/{safe_timestamp}.json"


async def _load_entity_async(
    entity: dict[str, Any],
    session: AsyncSession,
) -> LoadResult:
    settings = get_pipeline_settings()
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
        key = _sidecar_key(entity, settings.cams_sidecar_prefix)
        payload = json.dumps(entity, indent=2, sort_keys=True).encode("utf-8")
        await upload_object(key, payload, "application/json")
        garage_key = key

    return LoadResult(
        entity_id=entity_id,
        scorpio=scorpio_loaded,
        timescale=timescale_loaded,
        garage_key=garage_key,
    )


def load_air_quality_entity(entity: dict[str, Any]) -> LoadResult:
    """Bonobo load node: upsert to Scorpio, historize, upload JSON sidecar."""
    settings = get_pipeline_settings()
    if settings.dry_run:
        return LoadResult(
            entity_id=entity["id"],
            scorpio=False,
            timescale=False,
            garage_key=None,
        )
    return run_pipeline_async(
        lambda session: _load_entity_async(entity, session),
    )
