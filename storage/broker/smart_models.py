"""Builders for FIWARE Smart Data Model NGSI-LD entities."""

from datetime import UTC, datetime
from typing import Any

from broker.context import (
    ENTITY_TYPE_AIR_QUALITY,
    ENTITY_TYPE_POINT_OF_INTEREST,
    ENTITY_TYPE_WEATHER,
)
from broker.extensions import (
    CountryCode,
    DataSource,
    FacilityType,
    PilotCase,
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


def municipal_poi_entity_id(pilot_case: str, local_id: str) -> str:
    pilot = pilot_case.strip().lower()
    return f"urn:ngsi-ld:{ENTITY_TYPE_POINT_OF_INTEREST}:GeoTwin:municipal:{pilot}:{local_id}"


def is_municipal_poi_entity_id(entity_id: str) -> bool:
    marker = ":GeoTwin:municipal:"
    return marker in entity_id and ENTITY_TYPE_POINT_OF_INTEREST in entity_id


def _cross_border_attrs(
    *,
    municipality: str,
    pilot_case: PilotCase,
    country_code: CountryCode,
    data_source: DataSource,
) -> dict[str, Any]:
    return {
        "municipality": _property(municipality),
        "pilotCase": _property(pilot_case.value),
        "countryCode": _property(country_code.value),
        "dataSource": _property(data_source.value),
    }


def build_air_quality_observed(
    local_id: str,
    *,
    municipality: str,
    pilot_case: PilotCase,
    country_code: CountryCode,
    data_source: DataSource,
    coordinates: GeoCoordinates,
    pm25: float,
    air_quality_index: int,
    pm10: float | None = None,
    no2: float | None = None,
    o3: float | None = None,
    so2: float | None = None,
    is_forecast: bool = False,
    forecast_horizon_hours: int | None = None,
    date_observed: datetime | None = None,
) -> dict[str, Any]:
    observed = (date_observed or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")
    entity: dict[str, Any] = {
        "id": _entity_id(ENTITY_TYPE_AIR_QUALITY, local_id),
        "type": ENTITY_TYPE_AIR_QUALITY,
        "location": _geo_property(coordinates),
        "dateObserved": _property(observed),
        "pm25": _property(pm25, unitCode="UGM3"),
        "airQualityIndex": _property(air_quality_index),
        **_cross_border_attrs(
            municipality=municipality,
            pilot_case=pilot_case,
            country_code=country_code,
            data_source=data_source,
        ),
        "isForecast": _property(is_forecast),
    }
    if pm10 is not None:
        entity["pm10"] = _property(pm10, unitCode="UGM3")
    if no2 is not None:
        entity["no2"] = _property(no2, unitCode="UGM3")
    if o3 is not None:
        entity["o3"] = _property(o3, unitCode="UGM3")
    if so2 is not None:
        entity["so2"] = _property(so2, unitCode="UGM3")
    if forecast_horizon_hours is not None:
        entity["forecastHorizonHours"] = _property(forecast_horizon_hours)
    return entity


def build_weather_observed(
    local_id: str,
    *,
    municipality: str,
    pilot_case: PilotCase,
    country_code: CountryCode,
    data_source: DataSource,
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
        "temperature": _property(temperature, unitCode="CEL"),
        "relativeHumidity": _property(relative_humidity, unitCode="P1"),
        "windSpeed": _property(wind_speed, unitCode="MTS"),
        **_cross_border_attrs(
            municipality=municipality,
            pilot_case=pilot_case,
            country_code=country_code,
            data_source=data_source,
        ),
    }


def build_point_of_interest(
    local_id: str,
    *,
    name: str,
    municipality: str,
    pilot_case: PilotCase,
    country_code: CountryCode,
    coordinates: GeoCoordinates,
    category: str = "environmentalMonitoring",
    facility_type: FacilityType | None = None,
    vulnerability_score: float | None = None,
    data_source: DataSource | None = None,
    municipal_managed: bool = False,
) -> dict[str, Any]:
    entity_id = (
        municipal_poi_entity_id(pilot_case.value, local_id)
        if municipal_managed
        else _entity_id(ENTITY_TYPE_POINT_OF_INTEREST, local_id)
    )
    entity: dict[str, Any] = {
        "id": entity_id,
        "type": ENTITY_TYPE_POINT_OF_INTEREST,
        "location": _geo_property(coordinates),
        "name": _property(name),
        "municipality": _property(municipality),
        "pilotCase": _property(pilot_case.value),
        "countryCode": _property(country_code.value),
        "category": _property(category),
    }
    if data_source is not None:
        entity["dataSource"] = _property(data_source.value)
    if facility_type is not None:
        entity["facilityType"] = _property(facility_type.value)
    if vulnerability_score is not None:
        entity["vulnerabilityScore"] = _property(vulnerability_score)
    return entity


def geotwin_demo_entities() -> list[dict[str, Any]]:
    """Pilot municipality demo entities for Nestos and Sandanski."""
    return [
        build_air_quality_observed(
            "nestos-aq-001",
            municipality="Nestos",
            pilot_case=PilotCase.NESTOS,
            country_code=CountryCode.GR,
            data_source=DataSource.CAMS,
            coordinates=(24.692, 41.129),
            pm25=18.4,
            air_quality_index=42,
            pm10=28.0,
            no2=22.5,
            o3=48.0,
            so2=6.2,
        ),
        build_air_quality_observed(
            "sandanski-aq-001",
            municipality="Sandanski",
            pilot_case=PilotCase.SANDANSKI,
            country_code=CountryCode.BG,
            data_source=DataSource.CAMS,
            coordinates=(23.271, 41.567),
            pm25=22.1,
            air_quality_index=55,
            pm10=31.5,
            no2=19.8,
            o3=52.3,
            so2=7.1,
        ),
        build_weather_observed(
            "nestos-weather-001",
            municipality="Nestos",
            pilot_case=PilotCase.NESTOS,
            country_code=CountryCode.GR,
            data_source=DataSource.CAMS,
            coordinates=(24.692, 41.129),
            temperature=24.5,
            relative_humidity=58.0,
            wind_speed=2.4,
        ),
        build_weather_observed(
            "sandanski-weather-001",
            municipality="Sandanski",
            pilot_case=PilotCase.SANDANSKI,
            country_code=CountryCode.BG,
            data_source=DataSource.CAMS,
            coordinates=(23.271, 41.567),
            temperature=26.8,
            relative_humidity=45.0,
            wind_speed=1.8,
        ),
        build_point_of_interest(
            "nestos-school-001",
            name="Nestos primary school",
            municipality="Nestos",
            pilot_case=PilotCase.NESTOS,
            country_code=CountryCode.GR,
            coordinates=(24.695, 41.131),
            facility_type=FacilityType.SCHOOL,
            vulnerability_score=0.72,
        ),
        build_point_of_interest(
            "sandanski-hospital-001",
            name="Sandanski municipal hospital",
            municipality="Sandanski",
            pilot_case=PilotCase.SANDANSKI,
            country_code=CountryCode.BG,
            coordinates=(23.275, 41.569),
            facility_type=FacilityType.HOSPITAL,
            vulnerability_score=0.85,
        ),
    ]
