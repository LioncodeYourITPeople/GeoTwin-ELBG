"""Extract vulnerable facility PointOfInterest entities for the pilot."""

from __future__ import annotations

import logging

from sources.config import get_municipal_gis_settings
from sources.municipal_gis.models import MunicipalFacilityReading
from sources.municipal_gis.osm import fetch_osm_facilities
from sources.municipal_gis.service import (
    fetch_region_facilities_from_file,
    filter_within_bbox,
)
from sources.osm import osm_is_configured
from sources.pilot_regions import PILOT_REGIONS

from pipelines.async_bridge import run_async

logger = logging.getLogger(__name__)


def _region_has_municipal_file(region_id: str) -> bool:
    cfg = get_municipal_gis_settings()
    raw = cfg.nestos_path if region_id == "nestos" else cfg.sandanski_path
    if not raw or not str(raw).strip():
        return False
    from pathlib import Path

    return Path(str(raw).strip()).is_file()


def _readings_for_region(
    region,
    readings: list[MunicipalFacilityReading],
) -> list[MunicipalFacilityReading]:
    """Drop any facilities that fall outside the pilot AOI."""
    in_bbox = filter_within_bbox(readings, region.bbox)
    dropped = len(readings) - len(in_bbox)
    if dropped:
        logger.warning(
            "Dropped %d vulnerable facilities outside %s bbox",
            dropped,
            region.region_id,
        )
    return in_bbox


def extract_vulnerable_facilities() -> MunicipalFacilityReading:
    """Bonobo extract node: schools, hospitals, and care homes per pilot region."""
    for region in PILOT_REGIONS:
        if _region_has_municipal_file(region.region_id):
            readings = _readings_for_region(
                region,
                fetch_region_facilities_from_file(region),
            )
            for reading in readings:
                yield reading
            continue

        if not osm_is_configured():
            raise RuntimeError(
                f"No municipal GIS file for {region.region_id!r} and OSM is not configured "
                f"(set MUNICIPAL_GIS path or OSM_OVERPASS_URL/OSM_USER_AGENT)",
            )

        try:
            readings = _readings_for_region(
                region,
                run_async(fetch_osm_facilities(region)),
            )
        except Exception as exc:
            raise RuntimeError(
                f"OSM vulnerable-facility fetch failed for {region.region_id!r}",
            ) from exc

        if not readings:
            raise RuntimeError(
                f"OpenStreetMap returned no vulnerable facilities for {region.region_id!r}",
            )

        for reading in readings:
            yield reading
