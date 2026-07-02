"""Transform nodes — map source readings to NGSI-LD entities."""

from typing import Any

from broker.extensions import DataSource
from broker.smart_models import build_air_quality_observed, build_weather_observed

from pipelines.nodes.extract import (
    CamsIngestionRow,
    CamsReading,
    CamsWeatherReading,
)


def _to_celsius(temperature: float) -> float:
    """Convert CAMS 2m temperature (Kelvin) to Celsius when needed."""
    if temperature > 150:
        return round(temperature - 273.15, 2)
    return round(temperature, 2)


def _to_percent_humidity(value: float) -> float:
    if 0 <= value <= 1:
        return round(value * 100, 2)
    return round(value, 2)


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


def transform_cams_weather_reading(reading: CamsWeatherReading) -> dict[str, Any]:
    """Bonobo transform node: CAMS meteorology row → WeatherObserved entity."""
    return build_weather_observed(
        reading.local_id,
        municipality=reading.municipality,
        pilot_case=reading.pilot_case,
        country_code=reading.country_code,
        data_source=DataSource.CAMS,
        coordinates=reading.coordinates,
        temperature=_to_celsius(reading.temperature),
        relative_humidity=_to_percent_humidity(reading.relative_humidity),
        wind_speed=round(reading.wind_speed, 2),
        date_observed=reading.observed_at,
    )


def transform_cams_ingestion_row(row: CamsIngestionRow) -> dict[str, Any]:
    if row.kind == "weather":
        assert isinstance(row.payload, CamsWeatherReading)
        return transform_cams_weather_reading(row.payload)
    assert isinstance(row.payload, CamsReading)
    return transform_cams_reading(row.payload)
