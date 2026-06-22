"""Submit openEO indicator jobs for pilot regions."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.exceptions import SourceOperationError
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


def _mock_openeo_jobs() -> list[OpenEoJobRequest]:
    composite_start, composite_end = _composite_window()
    return [
        OpenEoJobRequest(
            indicator=indicator,
            pilot_region=region.region_id,
            job_id=f"mock-{indicator}-{region.region_id}",
            title=f"mock-{indicator}-{region.region_id}",
            composite_start=composite_start,
            composite_end=composite_end,
        )
        for indicator in sorted(INDICATOR_NAMES)
        for region in PILOT_REGIONS
    ]


async def _submit_openeo_jobs() -> list[OpenEoJobRequest]:
    settings = get_pipeline_settings()
    composite_start, composite_end = _composite_window()
    requests: list[OpenEoJobRequest] = []
    for indicator in sorted(INDICATOR_NAMES):
        for region in PILOT_REGIONS:
            graph = build_indicator_graph(
                indicator,
                region.bbox,
                composite_days=settings.sentinel_composite_days,
                max_cloud_cover=settings.sentinel_max_cloud_cover,
            )
            title = f"geotwin-{indicator}-{region.region_id}"
            job = await create_batch_job(graph, title=title)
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
    return requests


def extract_openeo_jobs() -> OpenEoJobRequest:
    """Bonobo extract node: submit one openEO job per indicator × pilot region."""
    settings = get_pipeline_settings()
    if settings.dry_run or settings.sentinel_openeo_use_mock or not openeo_is_configured():
        requests = _mock_openeo_jobs()
    else:
        try:
            requests = run_async(_submit_openeo_jobs())
        except SourceOperationError as exc:
            logger.warning("openEO job submission failed; falling back to mock jobs: %s", exc)
            requests = _mock_openeo_jobs()

    for request in requests:
        yield request
