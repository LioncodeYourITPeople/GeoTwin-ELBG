"""Transform downloaded rasters into validated layer payloads."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from pipelines.config import get_pipeline_settings
from pipelines.nodes.sentinel_openeo.download_openeo import DownloadedRaster
from pipelines.nodes.sentinel_openeo.transform_raster import (
    RasterMetadata,
    ensure_cog_tiff,
    validate_raster_bytes,
)
from sources.pilot_regions import PILOT_REGIONS


@dataclass(frozen=True)
class LayerPayload:
    indicator: str
    pilot_region: str
    observed_at: datetime
    composite_start: datetime
    composite_end: datetime
    storage_key: str
    crs: str
    bbox: tuple[float, float, float, float]
    stats: dict[str, Any]
    source_job_id: str
    raster_bytes: bytes
    valid: bool
    errors: list[str]


def _region_bbox(region_id: str) -> tuple[float, float, float, float]:
    for region in PILOT_REGIONS:
        if region.region_id == region_id:
            return region.bbox.as_tuple()
    return (0.0, 0.0, 0.0, 0.0)


def transform_raster_payload(downloaded: DownloadedRaster) -> LayerPayload:
    settings = get_pipeline_settings()
    request = downloaded.request
    metadata: RasterMetadata = validate_raster_bytes(
        downloaded.data,
        indicator=request.indicator,
        pilot_region=request.pilot_region,
        expected_bbox=_region_bbox(request.pilot_region),
        max_nodata_ratio=settings.sentinel_max_nodata_ratio,
    )
    raster_bytes = ensure_cog_tiff(downloaded.data) if metadata.valid else downloaded.data
    date_suffix = request.composite_end.strftime("%Y%m%d")
    storage_key = (
        f"{settings.sentinel_raster_prefix.rstrip('/')}/"
        f"{request.indicator}/{request.pilot_region}/{date_suffix}.tif"
    )
    return LayerPayload(
        indicator=request.indicator,
        pilot_region=request.pilot_region,
        observed_at=request.composite_end,
        composite_start=request.composite_start,
        composite_end=request.composite_end,
        storage_key=storage_key,
        crs=metadata.crs,
        bbox=metadata.bbox,
        stats=metadata.stats,
        source_job_id=request.job_id,
        raster_bytes=raster_bytes,
        valid=metadata.valid,
        errors=metadata.errors,
    )
