"""OpenStreetMap fetch helpers for vulnerable facilities."""

from __future__ import annotations

from sources.municipal_gis.models import MunicipalFacilityReading
from sources.municipal_gis.service import baseline_vulnerability_score
from sources.osm import fetch_vulnerable_facilities_in_bbox
from sources.osm.models import OsmElement
from sources.pilot_regions import PilotRegion

_AMENITY_TO_FACILITY = {
    "school": "school",
    "hospital": "hospital",
    "nursing_home": "care_home",
}


def _element_to_reading(
    element: OsmElement,
    *,
    region: PilotRegion,
) -> MunicipalFacilityReading | None:
    from broker.extensions import FacilityType

    tags = element.tags
    amenity = tags.get("amenity", "").lower()
    raw_type = _AMENITY_TO_FACILITY.get(amenity)
    if raw_type is None and tags.get("social_facility") == "nursing_home":
        raw_type = "care_home"
    if raw_type is None:
        return None
    if element.latitude is None or element.longitude is None:
        return None

    facility_type = FacilityType(raw_type)
    name = tags.get("name") or tags.get("name:en") or tags.get("name:el") or tags.get("name:bg")
    if not name:
        name = facility_type.value.replace("_", " ").title()

    return MunicipalFacilityReading(
        local_id=f"{region.region_id}-osm-{element.element_type}-{element.element_id}",
        name=name,
        municipality=region.municipality,
        pilot_case=region.pilot_case,
        country_code=region.country_code,
        longitude=element.longitude,
        latitude=element.latitude,
        facility_type=facility_type,
        vulnerability_score=baseline_vulnerability_score(facility_type),
        data_source="osm",
    )


async def fetch_osm_facilities(region: PilotRegion) -> list[MunicipalFacilityReading]:
    """Fetch schools, hospitals, and care homes from OpenStreetMap."""
    result = await fetch_vulnerable_facilities_in_bbox(region.bbox)
    readings: list[MunicipalFacilityReading] = []
    for element in result.elements:
        reading = _element_to_reading(element, region=region)
        if reading is not None:
            readings.append(reading)
    return readings
