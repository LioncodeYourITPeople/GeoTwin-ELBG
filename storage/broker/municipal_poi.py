"""Municipal dashboard-managed PointOfInterest entities."""

from __future__ import annotations

import csv
import io
import uuid
from dataclasses import dataclass
from typing import Any

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases, municipality_label, pilot_in_scope
from broker.context import ENTITY_TYPE_POINT_OF_INTEREST
from broker.extensions import (
    CountryCode,
    DataSource,
    FacilityType,
    PilotCase,
    facility_type_allowed_label,
)
from broker.ngsi_attrs import ngsi_property_value
from broker.scorpio_location_sync import coords_from_entity, pilot_region_for_point
from broker.smart_models import build_point_of_interest, is_municipal_poi_entity_id, municipal_poi_entity_id
from broker.validation import validate_entity_or_raise
from sources.municipal_gis.service import baseline_vulnerability_score
from sources.pilot_regions import PILOT_REGIONS


class MunicipalPoiError(ValueError):
    """Invalid municipal POI input or state."""


class MunicipalPoiCsvError(ValueError):
    """Invalid municipal POI CSV upload."""


MUNICIPAL_POI_CSV_MAX_ROWS = 500
MUNICIPAL_POI_CSV_COLUMNS: tuple[str, ...] = (
    "name",
    "facility_type",
    "longitude",
    "latitude",
)

_CSV_HEADER_ALIASES: dict[str, frozenset[str]] = {
    "name": frozenset({"name", "facility_name", "facility name"}),
    "facility_type": frozenset(
        {"facility_type", "facilitytype", "facility type", "type"},
    ),
    "longitude": frozenset({"longitude", "lon", "lng", "long"}),
    "latitude": frozenset({"latitude", "lat"}),
}


@dataclass(frozen=True, slots=True)
class MunicipalPoiCsvRow:
    line: int
    name: str
    facility_type: str
    longitude: float
    latitude: float


def parse_facility_type(raw: str) -> FacilityType:
    """Validate and normalize a facility type string."""
    try:
        return FacilityType(raw.strip().lower())
    except ValueError as exc:
        raise MunicipalPoiError(
            f"Invalid facility_type: {raw!r}. Allowed values: {facility_type_allowed_label()}",
        ) from exc


def _parse_csv_facility_type(line_no: int, raw: str) -> FacilityType:
    try:
        return FacilityType(raw.strip().lower())
    except ValueError as exc:
        raise MunicipalPoiCsvError(
            "Line "
            f"{line_no}: invalid facility_type {raw!r}; "
            f"allowed values: {facility_type_allowed_label()}",
        ) from exc


def _normalize_csv_header(label: str) -> str | None:
    normalized = label.strip().lower().replace(" ", "_")
    for canonical, aliases in _CSV_HEADER_ALIASES.items():
        if normalized in aliases:
            return canonical
    return None


def parse_municipal_poi_csv(text: str) -> list[MunicipalPoiCsvRow]:
    """Parse facility rows from CSV (header required)."""
    if not text.strip():
        raise MunicipalPoiCsvError("CSV file is empty")

    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise MunicipalPoiCsvError("CSV header row is required")

    column_map: dict[str, str] = {}
    for header in reader.fieldnames:
        if header is None:
            continue
        canonical = _normalize_csv_header(header)
        if canonical and canonical not in column_map:
            column_map[canonical] = header

    missing = [key for key in _CSV_HEADER_ALIASES if key not in column_map]
    if missing:
        raise MunicipalPoiCsvError(
            "CSV must include columns: name, facility_type, longitude, latitude",
        )

    rows: list[MunicipalPoiCsvRow] = []
    for line_no, raw in enumerate(reader, start=2):
        if len(rows) >= MUNICIPAL_POI_CSV_MAX_ROWS:
            raise MunicipalPoiCsvError(
                f"CSV exceeds the maximum of {MUNICIPAL_POI_CSV_MAX_ROWS} data rows",
            )
        if not raw or not any((value or "").strip() for value in raw.values()):
            continue

        name = (raw.get(column_map["name"]) or "").strip()
        facility_raw = (raw.get(column_map["facility_type"]) or "").strip()
        lon_raw = (raw.get(column_map["longitude"]) or "").strip()
        lat_raw = (raw.get(column_map["latitude"]) or "").strip()

        if name.startswith("#"):
            continue
        if not name:
            raise MunicipalPoiCsvError(f"Line {line_no}: name is required")
        if not facility_raw:
            raise MunicipalPoiCsvError(
                f"Line {line_no}: facility_type is required "
                f"(allowed: {facility_type_allowed_label()})",
            )
        facility = _parse_csv_facility_type(line_no, facility_raw)
        try:
            longitude = float(lon_raw)
            latitude = float(lat_raw)
        except ValueError as exc:
            raise MunicipalPoiCsvError(
                f"Line {line_no}: longitude and latitude must be numbers",
            ) from exc
        if not -180 <= longitude <= 180:
            raise MunicipalPoiCsvError(
                f"Line {line_no}: longitude must be between -180 and 180",
            )
        if not -90 <= latitude <= 90:
            raise MunicipalPoiCsvError(
                f"Line {line_no}: latitude must be between -90 and 90",
            )

        rows.append(
            MunicipalPoiCsvRow(
                line=line_no,
                name=name,
                facility_type=facility.value,
                longitude=longitude,
                latitude=latitude,
            ),
        )

    if not rows:
        raise MunicipalPoiCsvError("CSV contains no data rows")
    return rows


def format_municipal_pois_csv(summaries: list[dict[str, Any]]) -> str:
    """Serialize facility summaries for download (import-compatible columns)."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(MUNICIPAL_POI_CSV_COLUMNS))
    writer.writeheader()
    for row in summaries:
        longitude = row.get("longitude")
        latitude = row.get("latitude")
        writer.writerow(
            {
                "name": row.get("name") or "",
                "facility_type": row.get("facility_type") or "",
                "longitude": f"{float(longitude):.5f}" if longitude is not None else "",
                "latitude": f"{float(latitude):.5f}" if latitude is not None else "",
            },
        )
    return buffer.getvalue()


def is_municipal_managed_entity(entity: dict[str, Any]) -> bool:
    entity_id = str(entity.get("id") or "")
    if is_municipal_poi_entity_id(entity_id):
        return True
    source = ngsi_property_value(entity, "dataSource", entity_type=ENTITY_TYPE_POINT_OF_INTEREST)
    return str(source).strip().lower() == DataSource.MUNICIPAL.value.lower()


def normalize_entity_id(reference: str) -> str:
    ref = reference.strip()
    if ref.startswith("urn:"):
        return ref
    if ":" in ref:
        return ref
    return ref


def resolve_entity_id(reference: str, *, pilot_case: str | None = None) -> str:
    ref = reference.strip()
    if ref.startswith("urn:ngsi-ld:PointOfInterest:"):
        return ref
    if pilot_case:
        return municipal_poi_entity_id(pilot_case, ref)
    raise MunicipalPoiError("Full entity URN or pilot_case required to resolve id")


def _region_for_pilot(pilot_case: str):
    for region in PILOT_REGIONS:
        if region.region_id == pilot_case.strip().lower():
            return region
    return None


def assert_coordinates_in_pilot(longitude: float, latitude: float, pilot_case: str) -> None:
    region = _region_for_pilot(pilot_case)
    if region is None:
        raise MunicipalPoiError(f"Unknown pilot case: {pilot_case}")
    bbox = region.bbox
    if not (bbox.west <= longitude <= bbox.east and bbox.south <= latitude <= bbox.north):
        raise MunicipalPoiError(
            f"Coordinates ({longitude}, {latitude}) are outside the {pilot_case} pilot extent",
        )


def assert_user_pilot(user: User, pilot_case: str) -> None:
    allowed = allowed_pilot_cases(user)
    if not pilot_in_scope(pilot_case, allowed):
        raise MunicipalPoiError(f"Pilot case '{pilot_case}' is not in your scope")


def build_municipal_poi_entity(
    *,
    pilot_case: str,
    name: str,
    facility_type: FacilityType,
    longitude: float,
    latitude: float,
    local_id: str | None = None,
) -> dict[str, Any]:
    region = _region_for_pilot(pilot_case)
    if region is None:
        raise MunicipalPoiError(f"Unknown pilot case: {pilot_case}")

    assert_coordinates_in_pilot(longitude, latitude, pilot_case)
    slug = local_id or str(uuid.uuid4())
    score = baseline_vulnerability_score(facility_type)
    entity = build_point_of_interest(
        slug,
        name=name.strip(),
        municipality=region.municipality,
        pilot_case=PilotCase(region.pilot_case.value),
        country_code=region.country_code,
        coordinates=(longitude, latitude),
        category="publicBuilding",
        facility_type=facility_type,
        vulnerability_score=score,
        data_source=DataSource.MUNICIPAL,
        municipal_managed=True,
    )
    validate_entity_or_raise(entity)
    return entity


def pilot_case_from_entity(entity: dict[str, Any]) -> str | None:
    """Resolve pilot from municipal URN segment, properties, or coordinates."""
    entity_id = str(entity.get("id") or "")
    marker = ":GeoTwin:municipal:"
    if marker in entity_id:
        tail = entity_id.split(marker, maxsplit=1)[-1]
        pilot_segment, _, _ = tail.partition(":")
        if pilot_segment.strip():
            return pilot_segment.strip().lower()

    pilot = ngsi_property_value(entity, "pilotCase", entity_type=ENTITY_TYPE_POINT_OF_INTEREST)
    if pilot:
        return str(pilot).strip().lower()

    coords = coords_from_entity(entity)
    if coords:
        return pilot_region_for_point(coords[0], coords[1])
    return None


def municipal_poi_summary(entity: dict[str, Any]) -> dict[str, Any]:
    entity_id = str(entity.get("id") or "")
    pilot = pilot_case_from_entity(entity)
    facility = ngsi_property_value(entity, "facilityType", entity_type=ENTITY_TYPE_POINT_OF_INTEREST)
    name = ngsi_property_value(entity, "name", entity_type=ENTITY_TYPE_POINT_OF_INTEREST)
    longitude: float | None = None
    latitude: float | None = None
    coords = coords_from_entity(entity)
    if coords:
        longitude, latitude = coords
    score = ngsi_property_value(entity, "vulnerabilityScore", entity_type=ENTITY_TYPE_POINT_OF_INTEREST)
    local_id = entity_id.rsplit(":", maxsplit=1)[-1] if entity_id else ""
    return {
        "entity_id": entity_id,
        "local_id": local_id,
        "name": str(name) if name is not None else "",
        "pilot_case": str(pilot).strip().lower() if pilot else None,
        "municipality": municipality_label(str(pilot)) if pilot else None,
        "facility_type": str(facility) if facility else None,
        "longitude": longitude,
        "latitude": latitude,
        "vulnerability_score": float(score) if score is not None else None,
    }


def entity_matches_allowed_pilots(entity: dict[str, Any], allowed: tuple[str, ...]) -> bool:
    return pilot_in_scope(pilot_case_from_entity(entity), allowed)