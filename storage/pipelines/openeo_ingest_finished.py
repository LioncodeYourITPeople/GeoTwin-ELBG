#!/usr/bin/env python3
"""Ingest finished CDSE openEO jobs into Garage + PostGIS.

Use this when batch jobs already finished on CDSE (e.g. download previously
failed) so you do not need to re-submit expensive openEO processing.

Usage:
  make pipelines.sentinel-openeo-ingest
  # or: .venv/bin/python -m pipelines.openeo_ingest_finished
"""

from __future__ import annotations

import argparse
import logging
import re
from datetime import UTC, datetime, timedelta

from pipelines.config import get_pipeline_settings
from pipelines.async_bridge import run_with_pipeline_session
from pipelines.nodes.sentinel_openeo.download_openeo import DownloadedRaster
from pipelines.nodes.sentinel_openeo.extract_openeo import OpenEoJobRequest
from pipelines.nodes.sentinel_openeo.transform_payload import transform_raster_payload
from pipelines.nodes.sentinel_openeo.load_raster import _load_layer_async
from sources.health import clear_settings_cache
from sources.openeo.collections import INDICATOR_NAMES
from sources.openeo.service import (
    download_job_asset,
    list_job_results,
    list_jobs,
    openeo_is_configured,
)
from sources.pilot_regions import PILOT_REGIONS

logger = logging.getLogger(__name__)

_TITLE_RE = re.compile(
    r"^geotwin-(?P<indicator>[a-z0-9_]+)-(?P<region>[a-z0-9_]+)$",
    re.IGNORECASE,
)


def _parse_title(title: str | None) -> tuple[str, str] | None:
    if not title:
        return None
    match = _TITLE_RE.match(title.strip())
    if not match:
        return None
    indicator = match.group("indicator").lower()
    region = match.group("region").lower()
    if indicator not in INDICATOR_NAMES:
        return None
    if region not in {r.region_id for r in PILOT_REGIONS}:
        return None
    return indicator, region


def _created_at(job) -> datetime:
    raw = job.raw.get("created") if isinstance(job.raw, dict) else None
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            pass
    return datetime.fromtimestamp(0, tz=UTC)


async def _select_latest_finished(*, limit: int = 100) -> list[OpenEoJobRequest]:
    settings = get_pipeline_settings()
    jobs = await list_jobs(limit=limit)
    best: dict[tuple[str, str], object] = {}
    for job in jobs:
        if job.status.lower() != "finished":
            continue
        title = job.raw.get("title") if isinstance(job.raw, dict) else None
        parsed = _parse_title(str(title) if title else None)
        if parsed is None:
            continue
        key = parsed
        previous = best.get(key)
        if previous is None or _created_at(job) > _created_at(previous):
            best[key] = job

    end = datetime.now(UTC)
    start = end - timedelta(days=settings.sentinel_composite_days)
    requests: list[OpenEoJobRequest] = []
    for (indicator, region), job in sorted(best.items()):
        title = str(job.raw.get("title") or f"geotwin-{indicator}-{region}")
        requests.append(
            OpenEoJobRequest(
                indicator=indicator,
                pilot_region=region,
                job_id=job.job_id,
                title=title,
                composite_start=start,
                composite_end=end,
            ),
        )
    return requests


async def _ingest_one(request: OpenEoJobRequest) -> dict[str, object]:
    results = await list_job_results(request.job_id)
    if not results.assets:
        raise RuntimeError(f"job {request.job_id} has no downloadable assets")
    asset = results.assets[0]
    data = await download_job_asset(asset.href)
    downloaded = DownloadedRaster(request=request, data=data, asset_href=asset.href)
    payload = transform_raster_payload(downloaded)
    loaded = await run_with_pipeline_session(
        lambda session: _load_layer_async(session, payload),
    )
    return {
        "title": request.title,
        "job_id": request.job_id,
        "layer_id": loaded.layer_id,
        "storage_key": loaded.storage_key,
        "valid": loaded.valid,
        "errors": loaded.errors,
    }


async def _run(*, limit: int) -> int:
    clear_settings_cache()
    if not openeo_is_configured():
        raise SystemExit(
            "openEO is not configured (set OPENEO_BASE_URL and CDSE credentials)",
        )

    requests = await _select_latest_finished(limit=limit)
    if not requests:
        print("No finished geotwin-* openEO jobs found to ingest.")
        return 1

    print(f"Ingesting {len(requests)} finished openEO job(s):")
    ok = 0
    for request in requests:
        try:
            result = await _ingest_one(request)
            print(
                f"  OK {result['title']} → layer_id={result['layer_id']} "
                f"key={result['storage_key']} valid={result['valid']}",
            )
            if result["errors"]:
                print(f"     errors={result['errors']}")
            if result["valid"] and result["layer_id"] is not None:
                ok += 1
        except Exception as exc:  # noqa: BLE001
            detail = str(exc).strip() or repr(exc)
            print(f"  FAIL {request.title} ({request.job_id}): {detail}")
    print(f"Done: {ok}/{len(requests)} layers loaded.")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Max jobs to list from the openEO backend when selecting finished ones",
    )
    args = parser.parse_args(argv)
    import asyncio

    return asyncio.run(_run(limit=args.limit))


if __name__ == "__main__":
    raise SystemExit(main())
