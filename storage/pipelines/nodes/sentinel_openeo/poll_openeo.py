"""Poll openEO jobs until completion."""

from __future__ import annotations

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from pipelines.nodes.sentinel_openeo.extract_openeo import OpenEoJobRequest
from sources.openeo.service import openeo_is_configured, poll_job_until_done


def poll_openeo_job(request: OpenEoJobRequest) -> OpenEoJobRequest:
    settings = get_pipeline_settings()
    if (
        settings.dry_run
        or settings.sentinel_openeo_use_mock
        or not openeo_is_configured()
        or request.job_id.startswith("mock-")
    ):
        return request

    async def _poll() -> OpenEoJobRequest:
        await poll_job_until_done(
            request.job_id,
            interval=settings.openeo_poll_interval,
            timeout=settings.openeo_poll_timeout,
        )
        return request

    return run_async(_poll())
