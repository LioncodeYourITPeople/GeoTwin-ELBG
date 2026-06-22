"""Download openEO job raster assets."""

from __future__ import annotations

from dataclasses import dataclass

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from pipelines.nodes.sentinel_openeo.extract_openeo import OpenEoJobRequest
from pipelines.nodes.sentinel_openeo.transform_raster import mock_raster_bytes
from sources.openeo.service import download_job_asset, list_job_results, openeo_is_configured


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
            data=mock_raster_bytes(),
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
