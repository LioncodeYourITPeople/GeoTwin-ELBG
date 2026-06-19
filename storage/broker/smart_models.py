"""Builders for FIWARE Smart Data Model NGSI-LD entities."""

from datetime import UTC, datetime
from typing import Any

from broker.context import (
    ENTITY_TYPE_AIR_QUALITY,
    ENTITY_TYPE_POINT_OF_INTEREST,
    ENTITY_TYPE_WEATHER,
)

GeoCoordinates = tuple[float, float]  # longitude, latitude


def _property(value: Any, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"type": "Property", "value": value}
    payload.update(extra)
    return payload


def _geo_property(coordinates: GeoCoordinates) -> dict[str, Any]:
    return {
        "type": "GeoProperty",
        "value": {"type": "Point", "coordinates": list(coordinates)},
    }


def _entity_id(entity_type: str, local_id: str) -> str:
    return f"urn:ngsi-ld:{entity_type}:GeoTwin:local:{local_id}"


def build_air_quality_observed(
    local_id: str,
    *,
    municipality: str,
    coordinates: GeoCoordinates,
    pm25: float,
    air_quality_index: int,
    pm10: float | None = None,
    no2: float | None = None,
    date_observed: datetime | None = None,
) -> dict[str, Any]:
    observed = (date_observed or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")
    entity: dict[str, Any] = {
        "id": _entity_id(ENTITY_TYPE_AIR_QUALITY, local_id),
        "type": ENTITY_TYPE_AIR_QUALITY,
        "location": _geo_property(coordinates),
        "dateObserved": _property(observed),
        "municipality": _property(municipality),
        "pm25": _property(pm25, unitCode="UGM3"),
        "airQualityIndex": _property(air_quality_index),
    }
    if pm10 is not None:
        entity["pm10"] = _property(pm10, unitCode="UGM3")
    if no2 is not None:
        entity["no2"] = _property(no2, unitCode="UGM3")
    return entity


def build_weather_observed(
    local_id: str,
    *,
    municipality: str,
    coordinates: GeoCoordinates,
    temperature: float,
    relative_humidity: float,
    wind_speed: float,
    date_observed: datetime | None = None,
) -> dict[str, Any]:
    observed = (date_observed or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "id": _entity_id(ENTITY_TYPE_WEATHER, local_id),
        "type": ENTITY_TYPE_WEATHER,
        "location": _geo_property(coordinates),
        "dateObserved": _property(observed),
        "municipality": _property(municipality),
        "temperature": _property(temperature, unitCode="CEL"),
        "relativeHumidity": _property(relative_humidity, unitCode="P1"),
        "windSpeed": _property(wind_speed, unitCode="MTS"),
    }


def build_point_of_interest(
    local_id: str,
    *,
    name: str,
    municipality: str,
    coordinates: GeoCoordinates,
    category: str = "environmentalMonitoring",
) -> dict[str, Any]:
    return {
        "id": _entity_id(ENTITY_TYPE_POINT_OF_INTEREST, local_id),
        "type": ENTITY_TYPE_POINT_OF_INTEREST,
        "location": _geo_property(coordinates),
        "name": _property(name),
        "municipality": _property(municipality),
        "category": _property(category),
    }


def geotwin_demo_entities() -> list[dict[str, Any]]:
    """Pilot municipality demo entities for Nestos and Sandanski."""
    return [
        build_air_quality_observed(
            "nestos-aq-001",
            municipality="Nestos",
            coordinates=(24.692, 41.129),
            pm25=18.4,
            air_quality_index=42,
            pm10=28.0,
            no2=22.5,
        ),
        build_air_quality_observed(
            "sandanski-aq-001",
            municipality="Sandanski",
            coordinates=(23.271, 41.567),
            pm25=22.1,
            air_quality_index=55,
            pm10=31.5,
            no2=19.8,
        ),
        build_weather_observed(
            "nestos-weather-001",
            municipality="Nestos",
            coordinates=(24.692, 41.129),
            temperature=24.5,
            relative_humidity=58.0,
            wind_speed=2.4,
        ),
        build_weather_observed(
            "sandanski-weather-001",
            municipality="Sandanski",
            coordinates=(23.271, 41.567),
            temperature=26.8,
            relative_humidity=45.0,
            wind_speed=1.8,
        ),
        build_point_of_interest(
            "nestos-station-001",
            name="Nestos environmental monitoring station",
            municipality="Nestos",
            coordinates=(24.692, 41.129),
        ),
        build_point_of_interest(
            "sandanski-station-001",
            name="Sandanski environmental monitoring station",
            municipality="Sandanski",
            coordinates=(23.271, 41.567),
        ),
    ]
