"""Load vulnerable facilities from municipal GIS exports or OpenStreetMap."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from broker.extensions import FacilityType
from sources.config import MunicipalGisSettings, get_municipal_gis_settings
from sources.municipal_gis.models import MunicipalFacilityReading
from sources.models import GeoBBox
from sources.pilot_regions import PilotRegion

logger = logging.getLogger(__name__)

_FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

_AMENITY_TO_FACILITY: dict[str, FacilityType] = {
    "school": FacilityType.SCHOOL,
    "hospital": FacilityType.HOSPITAL,
    "nursing_home": FacilityType.CARE_HOME,
}

_BASELINE_VULNERABILITY: dict[FacilityType, float] = {
    FacilityType.SCHOOL: 0.65,
    FacilityType.HOSPITAL: 0.85,
    FacilityType.CARE_HOME: 0.90,
}


def baseline_vulnerability_score(facility_type: FacilityType) -> float:
    """Placeholder score by facility class until RF facility scoring is wired."""
    return _BASELINE_VULNERABILITY.get(facility_type, 0.5)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:64] or "facility"


def _resolve_facility_type(properties: dict[str, Any]) -> FacilityType | None:
    aliases = {
        **{key.value: key for key in FacilityType if key != FacilityType.MONITORING_STATION},
        **{key: value for key, value in _AMENITY_TO_FACILITY.items()},
        "schools": FacilityType.SCHOOL,
        "hospitals": FacilityType.HOSPITAL,
        "care-home": FacilityType.CARE_HOME,
        "nursing-home": FacilityType.CARE_HOME,
    }
    for key in ("facilityType", "facility_type", "type", "amenity"):
        raw = properties.get(key)
        if raw is None:
            continue
        normalized = str(raw).strip().lower()
        if normalized in aliases:
            return aliases[normalized]
        if properties.get("social_facility") == "nursing_home":
            return FacilityType.CARE_HOME
    return None


def _point_coordinates(geometry: dict[str, Any]) -> tuple[float, float] | None:
    geom_type = geometry.get("type")
    coords = geometry.get("coordinates")
    if geom_type == "Point" and isinstance(coords, list) and len(coords) >= 2:
        return float(coords[0]), float(coords[1])
    if geom_type == "MultiPoint" and isinstance(coords, list) and coords:
        first = coords[0]
        if isinstance(first, list) and len(first) >= 2:
            return float(first[0]), float(first[1])
    return None


def _facility_name(properties: dict[str, Any]) -> str:
    for key in ("name", "name:en", "name:el", "name:bg", "label"):
        value = properties.get(key)
        if value:
            return str(value).strip()
    facility_type = _resolve_facility_type(properties)
    if facility_type is not None:
        return facility_type.value.replace("_", " ").title()
    return "Unnamed facility"


def _parse_vulnerability_score(properties: dict[str, Any]) -> float | None:
    raw = properties.get("vulnerabilityScore", properties.get("vulnerability_score"))
    if raw is None:
        return None
    try:
        score = float(raw)
    except (TypeError, ValueError):
        return None
    if 0.0 <= score <= 1.0:
        return score
    return None


def _reading_from_feature(
    feature: dict[str, Any],
    *,
    region: PilotRegion,
    data_source: str,
) -> MunicipalFacilityReading | None:
    geometry = feature.get("geometry")
    if not isinstance(geometry, dict):
        return None
    coordinates = _point_coordinates(geometry)
    if coordinates is None:
        return None

    properties = feature.get("properties") or {}
    if not isinstance(properties, dict):
        properties = {}

    facility_type = _resolve_facility_type(properties)
    if facility_type is None:
        return None

    source_id = properties.get("sourceId") or properties.get("source_id")
    name = _facility_name(properties)
    local_id = (
        str(source_id).strip()
        if source_id
        else f"{region.region_id}-{_slugify(name)}-{facility_type.value}"
    )
    if not local_id.startswith(f"{region.region_id}-"):
        local_id = f"{region.region_id}-{local_id}"

    vulnerability_score = _parse_vulnerability_score(properties)
    if vulnerability_score is None:
        vulnerability_score = baseline_vulnerability_score(facility_type)

    longitude, latitude = coordinates
    return MunicipalFacilityReading(
        local_id=local_id,
        name=name,
        municipality=region.municipality,
        pilot_case=region.pilot_case,
        country_code=region.country_code,
        longitude=longitude,
        latitude=latitude,
        facility_type=facility_type,
        vulnerability_score=vulnerability_score,
        data_source=data_source,
    )


def parse_geojson_facilities(
    payload: dict[str, Any],
    *,
    region: PilotRegion,
    data_source: str = "municipal",
) -> list[MunicipalFacilityReading]:
    """Parse a GeoJSON FeatureCollection into facility readings."""
    features = payload.get("features") or []
    readings: list[MunicipalFacilityReading] = []
    for feature in features:
        if not isinstance(feature, dict):
            continue
        reading = _reading_from_feature(feature, region=region, data_source=data_source)
        if reading is not None:
            readings.append(reading)
    return readings


def load_geojson_file(
    path: Path,
    *,
    region: PilotRegion,
    data_source: str = "municipal",
) -> list[MunicipalFacilityReading]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Expected GeoJSON object in {path}")
    return parse_geojson_facilities(payload, region=region, data_source=data_source)


def _fixture_path(region_id: str) -> Path:
    return _FIXTURES_DIR / f"{region_id}.geojson"


def load_fixture_facilities(region: PilotRegion) -> list[MunicipalFacilityReading]:
    path = _fixture_path(region.region_id)
    if not path.is_file():
        raise FileNotFoundError(f"Missing municipal GIS fixture: {path}")
    return load_geojson_file(path, region=region, data_source="municipal-fixture")


def _region_path(settings: MunicipalGisSettings, region_id: str) -> Path | None:
    raw = settings.nestos_path if region_id == "nestos" else settings.sandanski_path
    if not raw or not str(raw).strip():
        return None
    return Path(str(raw).strip())


def fetch_region_facilities_from_file(
    region: PilotRegion,
    *,
    settings: MunicipalGisSettings | None = None,
    use_mock: bool = False,
) -> list[MunicipalFacilityReading]:
    """Resolve facilities from municipal GeoJSON path or bundled fixtures."""
    cfg = settings or get_municipal_gis_settings()

    municipal_path = _region_path(cfg, region.region_id)
    if municipal_path is not None and municipal_path.is_file():
        logger.info("Loading municipal GIS from %s", municipal_path)
        return load_geojson_file(municipal_path, region=region, data_source="municipal")

    if use_mock:
        return load_fixture_facilities(region)

    return load_fixture_facilities(region)


def filter_within_bbox(
    readings: list[MunicipalFacilityReading],
    bbox: GeoBBox,
) -> list[MunicipalFacilityReading]:
    """Keep only facilities whose coordinates fall inside the bbox."""
    return [
        reading
        for reading in readings
        if bbox.west <= reading.longitude <= bbox.east
        and bbox.south <= reading.latitude <= bbox.north
    ]
