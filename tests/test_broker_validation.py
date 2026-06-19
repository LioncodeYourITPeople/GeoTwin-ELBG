from broker.extensions import CountryCode, DataSource, PilotCase
from broker.smart_models import (
    build_air_quality_observed,
    build_point_of_interest,
    build_weather_observed,
)
from broker.validation import validate_entity, validate_entity_or_raise


def test_validate_air_quality_entity_passes() -> None:
    entity = build_air_quality_observed(
        "nestos-aq-001",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        data_source=DataSource.CAMS,
        coordinates=(24.692, 41.129),
        pm25=18.4,
        air_quality_index=42,
    )
    result = validate_entity(entity)
    assert result.valid
    assert not result.errors


def test_validate_weather_entity_passes() -> None:
    entity = build_weather_observed(
        "nestos-weather-001",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        data_source=DataSource.CAMS,
        coordinates=(24.692, 41.129),
        temperature=24.5,
        relative_humidity=58.0,
        wind_speed=2.4,
    )
    result = validate_entity(entity)
    assert result.valid


def test_validate_point_of_interest_passes() -> None:
    from broker.extensions import FacilityType

    entity = build_point_of_interest(
        "nestos-school-001",
        name="Nestos primary school",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        coordinates=(24.695, 41.131),
        facility_type=FacilityType.SCHOOL,
        vulnerability_score=0.72,
    )
    result = validate_entity(entity)
    assert result.valid


def test_validate_rejects_missing_required_field() -> None:
    entity = {
        "id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:bad",
        "type": "AirQualityObserved",
        "location": {
            "type": "GeoProperty",
            "value": {"type": "Point", "coordinates": [24.692, 41.129]},
        },
    }
    result = validate_entity(entity)
    assert not result.valid
    assert any("dateObserved" in error for error in result.errors)


def test_validate_rejects_invalid_coordinates() -> None:
    entity = build_air_quality_observed(
        "nestos-aq-bad",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        data_source=DataSource.CAMS,
        coordinates=(200.0, 41.129),
        pm25=18.4,
        air_quality_index=42,
    )
    result = validate_entity(entity)
    assert not result.valid


def test_validate_rejects_invalid_pilot_case() -> None:
    entity = build_air_quality_observed(
        "nestos-aq-bad",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        data_source=DataSource.CAMS,
        coordinates=(24.692, 41.129),
        pm25=18.4,
        air_quality_index=42,
    )
    entity["pilotCase"]["value"] = "invalid"
    result = validate_entity(entity)
    assert not result.valid
    assert any("pilotCase" in error for error in result.errors)


def test_validate_warns_on_unknown_attribute() -> None:
    entity = build_air_quality_observed(
        "nestos-aq-001",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        data_source=DataSource.CAMS,
        coordinates=(24.692, 41.129),
        pm25=18.4,
        air_quality_index=42,
    )
    entity["unknownField"] = {"type": "Property", "value": "x"}
    result = validate_entity(entity)
    assert result.valid
    assert any("unknownField" in warning for warning in result.warnings)


def test_validate_entity_or_raise_raises_on_error() -> None:
    entity = {"id": "bad", "type": "AirQualityObserved"}
    try:
        validate_entity_or_raise(entity)
        raised = False
    except ValueError:
        raised = True
    assert raised


def test_validate_rejects_unsupported_type() -> None:
    result = validate_entity(
        {"id": "urn:ngsi-ld:Device:1", "type": "Device"},
    )
    assert not result.valid
    assert any("Unsupported" in error for error in result.errors)
