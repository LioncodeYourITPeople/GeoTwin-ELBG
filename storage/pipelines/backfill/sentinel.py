"""Historical Sentinel STAC catalog backfill."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from pipelines.async_bridge import run_async
from pipelines.backfill.config import BackfillConfig
from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract_sentinel import (
    SentinelCatalogReading,
    _already_catalogued_ids,
    _item_to_reading,
)
from pipelines.nodes.load import load_sidecar
from pipelines.nodes.transform_sentinel import transform_sentinel_catalog_item
from sources.copernicus import (
    SENTINEL_2_COLLECTION,
    SENTINEL_5P_COLLECTION,
    copernicus_is_configured,
    search_sentinel2,
    search_sentinel5p,
)
from sources.models import TimeRange
from sources.pilot_regions import PILOT_BBOX

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SentinelBackfillResult:
    windows_processed: int
    items_loaded: int
    items_skipped: int = 0


def _fetch_window(start: datetime, end: datetime) -> list[SentinelCatalogReading]:
    settings = get_pipeline_settings()
    window = TimeRange(start=start, end=end)
    limit = settings.sentinel_search_limit
    s2 = run_async(search_sentinel2(PILOT_BBOX, window, limit=limit))
    s5p = run_async(search_sentinel5p(PILOT_BBOX, window, limit=limit))
    readings = [_item_to_reading(SENTINEL_2_COLLECTION, item) for item in s2.items]
    readings.extend(_item_to_reading(SENTINEL_5P_COLLECTION, item) for item in s5p.items)
    return readings


def _load_readings(
    readings: list[SentinelCatalogReading],
    *,
    known_ids: set[str],
) -> tuple[int, int]:
    """Upload new sidecars; skip STAC item IDs already present in Garage."""
    settings = get_pipeline_settings()
    loaded = 0
    skipped = 0
    for reading in readings:
        if reading.item_id in known_ids:
            skipped += 1
            continue
        payload = transform_sentinel_catalog_item(reading)
        load_sidecar(
            payload,
            prefix=settings.sentinel_sidecar_prefix,
            local_id=reading.item_id,
        )
        known_ids.add(reading.item_id)
        loaded += 1
    return loaded, skipped


def backfill_sentinel_catalog(config: BackfillConfig) -> SentinelBackfillResult:
    if not copernicus_is_configured():
        raise RuntimeError(
            "Copernicus CDSE is not configured (set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET)",
        )

    start = config.until
    end = config.end
    chunk = timedelta(days=config.sentinel_chunk_days)
    windows_processed = 0
    items_loaded = 0
    items_skipped = 0
    known_ids = _already_catalogued_ids()

    cursor = start
    while cursor < end:
        window_end = min(cursor + chunk, end)
        windows_processed += 1
        logger.info(
            "Sentinel STAC backfill window %s -> %s",
            cursor.isoformat(),
            window_end.isoformat(),
        )

        try:
            readings = _fetch_window(cursor, window_end)
        except Exception:
            logger.exception(
                "Sentinel STAC search failed for %s -> %s",
                cursor.isoformat(),
                window_end.isoformat(),
            )
            readings = []

        loaded, skipped = _load_readings(readings, known_ids=known_ids)
        items_loaded += loaded
        items_skipped += skipped
        cursor = window_end

    logger.info(
        "Sentinel STAC backfill loaded %d new sidecars (%d skipped as already catalogued)",
        items_loaded,
        items_skipped,
    )
    return SentinelBackfillResult(
        windows_processed=windows_processed,
        items_loaded=items_loaded,
        items_skipped=items_skipped,
    )
