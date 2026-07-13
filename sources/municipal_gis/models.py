"""Municipal vulnerability facility records."""

from __future__ import annotations

from dataclasses import dataclass

from broker.extensions import CountryCode, FacilityType, PilotCase


@dataclass(frozen=True, slots=True)
class MunicipalFacilityReading:
    """A school, hospital, or care home from municipal GIS or OSM."""

    local_id: str
    name: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    longitude: float
    latitude: float
    facility_type: FacilityType
    vulnerability_score: float | None = None
    data_source: str = "municipal"
