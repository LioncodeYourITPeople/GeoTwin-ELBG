"""Transform nodes — validate vulnerable facility PointOfInterest entities."""

from __future__ import annotations

from typing import Any

from broker.smart_models import build_point_of_interest
from sources.municipal_gis.models import MunicipalFacilityReading
from sources.municipal_gis.service import baseline_vulnerability_score


def transform_vulnerable_facility(reading: MunicipalFacilityReading) -> dict[str, Any]:
    """Bonobo transform node: municipal facility → NGSI-LD PointOfInterest."""
    vulnerability_score = reading.vulnerability_score
    if vulnerability_score is None:
        vulnerability_score = baseline_vulnerability_score(reading.facility_type)

    return build_point_of_interest(
        reading.local_id,
        name=reading.name,
        municipality=reading.municipality,
        pilot_case=reading.pilot_case,
        country_code=reading.country_code,
        coordinates=(reading.longitude, reading.latitude),
        category="publicBuilding",
        facility_type=reading.facility_type,
        vulnerability_score=vulnerability_score,
    )
