from broker.ngsi_attrs import infer_pilot_case, ngsi_property_value
from broker.extensions import GEOTWIN_TERMS


def test_ngsi_property_value_reads_compact_key() -> None:
    entity = {"pilotCase": {"type": "Property", "value": "nestos"}}
    assert ngsi_property_value(entity, "pilotCase") == "nestos"


def test_ngsi_property_value_reads_expanded_geotwin_iri() -> None:
    entity = {
        "type": "AirQualityObserved",
        GEOTWIN_TERMS["pilotCase"]: {"type": "Property", "value": "sandanski"},
    }
    assert ngsi_property_value(entity, "pilotCase", entity_type="AirQualityObserved") == "sandanski"


def test_infer_pilot_case_from_expanded_iri() -> None:
    entity = {
        "id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001",
        "type": "AirQualityObserved",
        GEOTWIN_TERMS["pilotCase"]: {"type": "Property", "value": "nestos"},
    }
    assert infer_pilot_case(entity) == "nestos"


def test_infer_pilot_case_falls_back_to_entity_id() -> None:
    entity = {
        "id": "urn:ngsi-ld:WeatherObserved:GeoTwin:local:sandanski-weather-001",
        "type": "WeatherObserved",
    }
    assert infer_pilot_case(entity) == "sandanski"


def test_ngsi_property_value_reads_expanded_vulnerability_score() -> None:
    entity = {
        "type": "PointOfInterest",
        GEOTWIN_TERMS["vulnerabilityScore"]: {"type": "Property", "value": 0.72},
    }
    assert ngsi_property_value(
        entity,
        "vulnerabilityScore",
        entity_type="PointOfInterest",
    ) == 0.72
