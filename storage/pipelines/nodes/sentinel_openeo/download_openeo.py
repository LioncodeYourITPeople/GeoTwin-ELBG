"""Download openEO job raster assets."""

from __future__ import annotations

from dataclasses import dataclass

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from pipelines.nodes.sentinel_openeo.extract_openeo import OpenEoJobRequest
from pipelines.nodes.sentinel_openeo.transform_raster import mock_raster_bytes
from sources.openeo.service import download_job_asset, list_job_results, openeo_is_configured
from sources.pilot_regions import PILOT_REGIONS

_MOCK_INDICATOR_VALUES = {
    "ndvi": 0.42,
    "no2": 50.0,
    "aerosol": 0.15,
    "lst": 295.0,
}


def _mock_raster_for_request(request: OpenEoJobRequest) -> bytes:
    value = _MOCK_INDICATOR_VALUES.get(request.indicator, 0.42)
    bbox = next(
        (region.bbox.as_tuple() for region in PILOT_REGIONS if region.region_id == request.pilot_region),
        (24.55, 41.05, 24.85, 41.25),
    )
    return mock_raster_bytes(value=value, bbox=bbox)


@dataclass(frozen=True)
class DownloadedRaster:
    request: OpenEoJobRequest
    data: bytes
    asset_href: str | None


def download_openeo_raster(request: OpenEoJobRequest) -> DownloadedRaster:
    settings = get_pipeline_settings()
    if (
        settings.dry_run
        or settings.sentinel_openeo_use_mock
        or not openeo_is_configured()
        or request.job_id.startswith("mock-")
    ):
        return DownloadedRaster(
            request=request,
            data=_mock_raster_for_request(request),
            asset_href=None,
        )

    async def _download() -> DownloadedRaster:
        results = await list_job_results(request.job_id)
        if not results.assets:
            raise ValueError(f"openEO job {request.job_id} returned no assets")
        asset = results.assets[0]
        data = await download_job_asset(asset.href)
        return DownloadedRaster(request=request, data=data, asset_href=asset.href)

    return run_async(_download())
