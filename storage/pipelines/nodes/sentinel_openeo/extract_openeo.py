"""Submit openEO indicator jobs for pilot regions."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.exceptions import SourceAuthError, SourceOperationError
from sources.openeo.collections import INDICATOR_NAMES
from sources.openeo.graphs import build_indicator_graph
from sources.openeo.service import create_batch_job, openeo_is_configured
from sources.pilot_regions import PILOT_REGIONS

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OpenEoJobRequest:
    indicator: str
    pilot_region: str
    job_id: str
    title: str
    composite_start: datetime
    composite_end: datetime


def _composite_window() -> tuple[datetime, datetime]:
    settings = get_pipeline_settings()
    end = datetime.now(UTC)
    start = end - timedelta(days=settings.sentinel_composite_days)
    return start, end


async def _submit_openeo_jobs() -> list[OpenEoJobRequest]:
    settings = get_pipeline_settings()
    composite_start, composite_end = _composite_window()
    requests: list[OpenEoJobRequest] = []
    failures: list[str] = []
    pairs = [
        (indicator, region)
        for indicator in sorted(INDICATOR_NAMES)
        for region in PILOT_REGIONS
    ]
    for index, (indicator, region) in enumerate(pairs):
        if index > 0 and settings.openeo_submit_delay > 0:
            await asyncio.sleep(settings.openeo_submit_delay)
        title = f"geotwin-{indicator}-{region.region_id}"
        try:
            graph = build_indicator_graph(
                indicator,
                region.bbox,
                composite_days=settings.sentinel_composite_days,
                max_cloud_cover=settings.sentinel_max_cloud_cover,
            )
            job = await create_batch_job(graph, title=title)
        except (SourceOperationError, SourceAuthError, ValueError) as exc:
            message = f"{title}: {exc}"
            failures.append(message)
            logger.warning("openEO job submission skipped (%s)", message)
            continue

        requests.append(
            OpenEoJobRequest(
                indicator=indicator,
                pilot_region=region.region_id,
                job_id=job.job_id,
                title=title,
                composite_start=composite_start,
                composite_end=composite_end,
            ),
        )

    if not requests:
        detail = "; ".join(failures) if failures else "no indicator/region pairs"
        raise RuntimeError(f"openEO job submission failed for all jobs: {detail}")
    if failures:
        logger.warning(
            "Continuing with %d/%d openEO jobs after %d failure(s)",
            len(requests),
            len(pairs),
            len(failures),
        )
    return requests


def extract_openeo_jobs() -> OpenEoJobRequest:
    """Bonobo extract node: submit one openEO job per indicator × pilot region."""
    if not openeo_is_configured():
        raise RuntimeError(
            "openEO is not configured (set OPENEO_BASE_URL plus either "
            "CDSE_CLIENT_ID+CDSE_CLIENT_SECRET or "
            "CDSE_REFRESH_TOKEN with OPENEO_OIDC_CLIENT_ID; try make auth.openeo-login)",
        )
    try:
        requests = run_async(_submit_openeo_jobs())
    except (SourceOperationError, SourceAuthError) as exc:
        raise RuntimeError(f"openEO job submission failed: {exc}") from exc

    for request in requests:
        yield request
