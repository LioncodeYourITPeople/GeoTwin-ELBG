"""Transform nodes — EEA stations to NGSI-LD PointOfInterest entities."""

from typing import Any

from broker.extensions import FacilityType
from broker.smart_models import build_point_of_interest

from pipelines.nodes.extract_eea import EeaStationReading


def transform_eea_station(reading: EeaStationReading) -> dict[str, Any]:
    """Bonobo transform node: EEA station → PointOfInterest (monitoring station)."""
    return build_point_of_interest(
        reading.local_id,
        name=reading.name,
        municipality=reading.municipality,
        pilot_case=reading.pilot_case,
        country_code=reading.country_code,
        coordinates=reading.coordinates,
        category="environmentalMonitoring",
        facility_type=FacilityType.MONITORING_STATION,
    )
