"""Poll openEO jobs until completion."""

from __future__ import annotations

import logging

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from pipelines.nodes.sentinel_openeo.extract_openeo import OpenEoJobRequest
from sources.exceptions import SourceOperationError
from sources.openeo.service import openeo_is_configured, poll_job_until_done

logger = logging.getLogger(__name__)


def poll_openeo_job(request: OpenEoJobRequest):
    """Poll one job; skip (do not forward) jobs that finish in error."""
    if not openeo_is_configured():
        raise RuntimeError(
            "openEO is not configured (set OPENEO_BASE_URL and CDSE_CLIENT_ID/SECRET)",
        )

    settings = get_pipeline_settings()

    async def _poll() -> None:
        await poll_job_until_done(
            request.job_id,
            interval=settings.openeo_poll_interval,
            timeout=settings.openeo_poll_timeout,
        )

    try:
        run_async(_poll())
    except SourceOperationError as exc:
        logger.warning(
            "Skipping failed openEO job %s (%s): %s",
            request.job_id,
            request.title,
            exc,
        )
        return

    yield request
