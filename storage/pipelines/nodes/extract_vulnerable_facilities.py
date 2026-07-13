"""Extract vulnerable facility PointOfInterest entities for the pilot."""

from __future__ import annotations

import logging

from sources.config import get_municipal_gis_settings
from sources.municipal_gis.models import MunicipalFacilityReading
from sources.municipal_gis.osm import fetch_osm_facilities
from sources.municipal_gis.service import fetch_region_facilities_from_file
from sources.osm import osm_is_configured
from sources.pilot_regions import PILOT_REGIONS

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings

logger = logging.getLogger(__name__)


def _region_has_municipal_file(region_id: str) -> bool:
    cfg = get_municipal_gis_settings()
    raw = cfg.nestos_path if region_id == "nestos" else cfg.sandanski_path
    if not raw or not str(raw).strip():
        return False
    from pathlib import Path

    return Path(str(raw).strip()).is_file()


def extract_vulnerable_facilities() -> MunicipalFacilityReading:
    """Bonobo extract node: schools, hospitals, and care homes per pilot region."""
    settings = get_pipeline_settings()
    use_mock = settings.municipal_gis_use_mock

    for region in PILOT_REGIONS:
        if _region_has_municipal_file(region.region_id) or use_mock:
            readings = fetch_region_facilities_from_file(
                region,
                use_mock=use_mock,
            )
            for reading in readings:
                yield reading
            continue

        if osm_is_configured():
            try:
                readings = run_async(fetch_osm_facilities(region))
                if readings:
                    for reading in readings:
                        yield reading
                    continue
            except Exception as exc:
                logger.warning(
                    "OSM vulnerable-facility fetch failed for %s; using bundled fixture: %s",
                    region.region_id,
                    exc,
                )

        for reading in fetch_region_facilities_from_file(region, use_mock=True):
            yield reading
