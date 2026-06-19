"""Transform nodes — map source readings to NGSI-LD entities."""

from typing import Any

from broker.extensions import DataSource
from broker.smart_models import build_air_quality_observed

from pipelines.nodes.extract import CamsReading


def transform_cams_reading(reading: CamsReading) -> dict[str, Any]:
    """Bonobo transform node: CAMS row → AirQualityObserved entity."""
    return build_air_quality_observed(
        reading.local_id,
        municipality=reading.municipality,
        pilot_case=reading.pilot_case,
        country_code=reading.country_code,
        data_source=DataSource.CAMS,
        coordinates=reading.coordinates,
        pm25=reading.pm25,
        air_quality_index=reading.air_quality_index,
        pm10=reading.pm10,
        no2=reading.no2,
        o3=reading.o3,
        so2=reading.so2,
        date_observed=reading.observed_at,
    )
