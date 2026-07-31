"""Extract nodes — Sentinel-2 / Sentinel-5P STAC catalog metadata.

Empty catalog search is a valid steady-state outcome. Callers must **not**
fall back to mock scenes when the catalog is empty.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from broker.extensions import CountryCode, PilotCase

from files.service import garage_is_configured, get_object_bytes, list_objects_by_prefix
from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.copernicus import (
    SENTINEL_2_COLLECTION,
    SENTINEL_5P_COLLECTION,
    copernicus_is_configured,
    search_sentinel2,
    search_sentinel5p,
)
from sources.copernicus.models import StacItem
from sources.models import TimeRange
from sources.pilot_regions import PILOT_BBOX

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SentinelCatalogReading:
    collection: str
    item_id: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    datetime: str | None
    bbox: list[float]
    asset_hrefs: dict[str, str]
    properties: dict[str, Any]


def _region_label() -> tuple[str, PilotCase, CountryCode]:
    # Catalog search spans both pilots; attribute to the cross-border extent.
    return "Nestos-Sandanski", PilotCase.NESTOS, CountryCode.GR


def _item_to_reading(collection: str, item: StacItem) -> SentinelCatalogReading:
    municipality, pilot_case, country_code = _region_label()
    return SentinelCatalogReading(
        collection=collection,
        item_id=item.id,
        municipality=municipality,
        pilot_case=pilot_case,
        country_code=country_code,
        datetime=str(item.datetime) if item.datetime is not None else None,
        bbox=item.bbox,
        asset_hrefs={name: asset.href for name, asset in item.assets.items()},
        properties=item.properties,
    )


def _search_window() -> TimeRange:
    end = datetime.now(UTC)
    start = end - timedelta(days=14)
    return TimeRange(start=start, end=end)


async def _read_sidecar_ids(prefix: str) -> set[str]:
    """Read item IDs from existing sidecars in Garage (async)."""
    ids: set[str] = set()
    objects = await list_objects_by_prefix(prefix, limit=None)
    for obj in objects:
        if not obj.key.endswith(".json"):
            continue
        try:
            body = await get_object_bytes(obj.key)
            doc = json.loads(body)
            item_id = doc.get("itemId")
            if item_id:
                ids.add(str(item_id))
        except Exception:
            continue
    return ids


def _already_catalogued_ids() -> set[str]:
    """Read known item IDs from existing sidecars in Garage.

    Best-effort: returns empty set on any failure so discovery still runs.
    """
    if not garage_is_configured():
        return set()
    try:
        settings = get_pipeline_settings()
        return run_async(_read_sidecar_ids(settings.sentinel_sidecar_prefix))
    except Exception:
        logger.debug("Could not list already-catalogued Sentinel sidecars", exc_info=True)
        return set()


def _fetch_live_catalog() -> list[SentinelCatalogReading]:
    settings = get_pipeline_settings()
    window = _search_window()
    limit = settings.sentinel_search_limit
    known_ids = _already_catalogued_ids()
    s2 = run_async(search_sentinel2(PILOT_BBOX, window, limit=limit))
    s5p = run_async(search_sentinel5p(PILOT_BBOX, window, limit=limit))
    readings: list[SentinelCatalogReading] = []
    for item in s2.items:
        if item.id in known_ids:
            continue
        readings.append(_item_to_reading(SENTINEL_2_COLLECTION, item))
        known_ids.add(item.id)
    for item in s5p.items:
        if item.id in known_ids:
            continue
        readings.append(_item_to_reading(SENTINEL_5P_COLLECTION, item))
        known_ids.add(item.id)
    return readings


def extract_sentinel_catalog() -> SentinelCatalogReading:
    """Bonobo extract node: yield Sentinel STAC metadata for the pilot bbox."""
    if not copernicus_is_configured():
        raise RuntimeError(
            "Copernicus CDSE is not configured (set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET)",
        )

    readings = _fetch_live_catalog()
    for reading in readings:
        yield reading
