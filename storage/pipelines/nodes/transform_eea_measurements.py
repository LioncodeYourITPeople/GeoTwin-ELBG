"""Transform nodes — EEA measurements to NGSI-LD AirQualityObserved."""

from typing import Any

from broker.extensions import DataSource
from broker.smart_models import build_air_quality_observed

from pipelines.nodes.extract_eea_measurements import EeaMeasurementReading


def transform_eea_measurement(reading: EeaMeasurementReading) -> dict[str, Any]:
    """Bonobo transform node: EEA station series → AirQualityObserved (dataSource=EEA)."""
    pm25 = reading.pm25 if reading.pm25 is not None else 0.0
    return build_air_quality_observed(
        reading.local_id,
        municipality=reading.municipality,
        pilot_case=reading.pilot_case,
        country_code=reading.country_code,
        data_source=DataSource.EEA,
        coordinates=reading.coordinates,
        pm25=pm25,
        air_quality_index=reading.air_quality_index,
        pm10=reading.pm10,
        no2=reading.no2,
        o3=reading.o3,
        so2=reading.so2,
        date_observed=reading.observed_at,
    )
