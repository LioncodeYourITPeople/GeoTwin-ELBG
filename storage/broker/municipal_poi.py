"""Municipal dashboard-managed PointOfInterest entities."""

from __future__ import annotations

import uuid
from typing import Any

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases, municipality_label, pilot_in_scope
from broker.context import ENTITY_TYPE_POINT_OF_INTEREST
from broker.extensions import CountryCode, DataSource, FacilityType, PilotCase
from broker.ngsi_attrs import ngsi_property_value
from broker.scorpio_location_sync import coords_from_entity, pilot_region_for_point
from broker.smart_models import build_point_of_interest, is_municipal_poi_entity_id, municipal_poi_entity_id
from broker.validation import validate_entity_or_raise
from sources.municipal_gis.service import baseline_vulnerability_score
from sources.pilot_regions import PILOT_REGIONS


class MunicipalPoiError(ValueError):
    """Invalid municipal POI input or state."""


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