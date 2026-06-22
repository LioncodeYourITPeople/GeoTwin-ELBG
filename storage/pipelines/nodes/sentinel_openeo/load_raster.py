"""Persist environmental raster layers to Garage and PostGIS."""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from db.raster_layers import create_raster_layer
from files.config import build_public_object_url, get_garage_settings
from files.service import garage_is_configured, upload_object

from pipelines.async_bridge import run_pipeline_async
from pipelines.config import get_pipeline_settings
from pipelines.nodes.sentinel_openeo.transform_payload import LayerPayload


@dataclass(frozen=True)
class RasterLoadResult:
    layer_id: int | None
    storage_key: str | None
    public_url: str | None
    valid: bool
    errors: list[str]


async def _load_layer_async(session: AsyncSession, payload: LayerPayload) -> RasterLoadResult:
    if not payload.valid:
        return RasterLoadResult(
            layer_id=None,
            storage_key=None,
            public_url=None,
            valid=False,
            errors=payload.errors,
        )

    public_url: str | None = None
    if garage_is_configured():
        await upload_object(payload.storage_key, payload.raster_bytes, "image/tiff")
        settings = get_garage_settings()
        public_url = build_public_object_url(payload.storage_key, settings=settings)
        sidecar_key = payload.storage_key.replace(".tif", ".json")
        sidecar = {
            "indicator": payload.indicator,
            "pilotRegion": payload.pilot_region,
            "storageKey": payload.storage_key,
            "publicUrl": public_url,
            "stats": payload.stats,
            "sourceJobId": payload.source_job_id,
        }
        await upload_object(
            sidecar_key,
            json.dumps(sidecar, indent=2).encode("utf-8"),
            "application/json",
        )

    layer = await create_raster_layer(
        session,
        indicator=payload.indicator,
        pilot_region=payload.pilot_region,
        observed_at=payload.observed_at,
        composite_start=payload.composite_start,
        composite_end=payload.composite_end,
        storage_key=payload.storage_key,
        public_url=public_url,
        crs=payload.crs,
        bbox=payload.bbox,
        stats=payload.stats,
        source_job_id=payload.source_job_id,
        raster_bytes=payload.raster_bytes,
    )
    return RasterLoadResult(
        layer_id=layer.id,
        storage_key=payload.storage_key,
        public_url=public_url,
        valid=True,
        errors=[],
    )


def load_raster_layer(payload: LayerPayload) -> RasterLoadResult:
    settings = get_pipeline_settings()
    if settings.dry_run:
        return RasterLoadResult(
            layer_id=None,
            storage_key=payload.storage_key,
            public_url=None,
            valid=payload.valid,
            errors=payload.errors,
        )
    return run_pipeline_async(lambda session: _load_layer_async(session, payload))
