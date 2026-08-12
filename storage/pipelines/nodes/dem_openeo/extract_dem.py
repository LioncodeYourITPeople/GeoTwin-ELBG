"""Submit openEO DEM jobs for pilot regions."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from pipelines.nodes.sentinel_openeo.extract_openeo import OpenEoJobRequest
from sources.exceptions import SourceAuthError, SourceOperationError
from sources.openeo.collections import DEM_INDICATOR
from sources.openeo.graphs import build_indicator_graph
from sources.openeo.service import create_batch_job, openeo_is_configured
from sources.pilot_regions import PILOT_REGIONS

logger = logging.getLogger(__name__)


async def _submit_dem_jobs() -> list[OpenEoJobRequest]:
    settings = get_pipeline_settings()
    end = datetime.now(UTC)
    start = datetime(2011, 1, 1, tzinfo=UTC)
    requests: list[OpenEoJobRequest] = []
    failures: list[str] = []
    for index, region in enumerate(PILOT_REGIONS):
        if index > 0 and settings.openeo_submit_delay > 0:
            await asyncio.sleep(settings.openeo_submit_delay)
        title = f"geotwin-{DEM_INDICATOR}-{region.region_id}"
        try:
            graph = build_indicator_graph(DEM_INDICATOR, region.bbox)
            job = await create_batch_job(graph, title=title)
        except (SourceOperationError, SourceAuthError, ValueError) as exc:
            message = f"{title}: {exc}"
            failures.append(message)
            logger.warning("openEO DEM job submission skipped (%s)", message)
            continue
        requests.append(
            OpenEoJobRequest(
                indicator=DEM_INDICATOR,
                pilot_region=region.region_id,
                job_id=job.job_id,
                title=title,
                composite_start=start,
                composite_end=end,
            ),
        )

    if not requests:
        detail = "; ".join(failures) if failures else "no pilot regions"
        raise RuntimeError(f"openEO DEM job submission failed for all jobs: {detail}")
    return requests


def extract_dem_jobs() -> OpenEoJobRequest:
    """Bonobo extract node: submit one COPERNICUS_30 DEM job per pilot region."""
    if not openeo_is_configured():
        raise RuntimeError(
            "openEO is not configured (set OPENEO_BASE_URL plus either "
            "CDSE_CLIENT_ID+CDSE_CLIENT_SECRET or "
            "CDSE_REFRESH_TOKEN with OPENEO_OIDC_CLIENT_ID; try make auth.openeo-login)",
        )
    try:
        requests = run_async(_submit_dem_jobs())
    except (SourceOperationError, SourceAuthError) as exc:
        raise RuntimeError(f"openEO DEM job submission failed: {exc}") from exc
    for request in requests:
        yield request
