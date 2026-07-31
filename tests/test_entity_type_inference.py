"""Tests for NGSI-LD entity type inference (notification partial entities)."""

from __future__ import annotations

from broker.entity_utils import compact_entity, ensure_entity_type, infer_entity_type
from broker.historization import _entity_type
from broker.validation import validate_entity


def test_infer_type_from_urn_when_type_missing() -> None:
    entity = {
        "id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:sandanski-aq-001",
        "pm25": {"type": "Property", "value": 18.2},
    }
    assert infer_entity_type(entity) == "AirQualityObserved"
    ensured = ensure_entity_type(entity)
    assert ensured["type"] == "AirQualityObserved"
    assert _entity_type(entity) == "AirQualityObserved"


def test_infer_type_from_at_type() -> None:
    entity = {
        "id": "urn:ngsi-ld:WeatherObserved:x",
        "@type": "WeatherObserved",
    }
    assert infer_entity_type(entity) == "WeatherObserved"


def test_compact_entity_infers_type_before_term_map() -> None:
    entity = {
        "id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001",
        "pm25": {"type": "Property", "value": 10},
    }
    compacted = compact_entity(entity)
    assert compacted["type"] == "AirQualityObserved"


def test_compact_entity_maps_smartdatamodels_expanded_uris() -> None:
    """Scorpio notifications expand SDM @context to smartdatamodels.org URIs."""
    entity = {
        "id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:sandanski-aq-001",
        "type": "AirQualityObserved",
        "https://smartdatamodels.org/dateObserved": {
            "type": "Property",
            "value": "2026-07-31T10:00:00Z",
        },
        "https://smartdatamodels.org/dataModel.Environment/pm25": {
            "type": "Property",
            "value": 18.2,
        },
        "https://smartdatamodels.org/dataModel.Environment/no2": {
            "type": "Property",
            "value": 12.0,
        },
        "https://smartdatamodels.org/dataModel.Environment/airQualityIndex": {
            "type": "Property",
            "value": 2,
        },
    }
    compacted = compact_entity(entity)
    assert "dateObserved" in compacted
    assert "pm25" in compacted
    assert "no2" in compacted
    assert "airQualityIndex" in compacted
    assert compacted["pm25"]["value"] == 18.2
    result = validate_entity(compacted)
    assert not any(w.startswith("Unknown attribute: https://") for w in result.warnings)


def test_validate_entity_accepts_urn_inferred_type() -> None:
    entity = {
        "id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:sandanski-aq-001",
        "location": {
            "type": "GeoProperty",
            "value": {"type": "Point", "coordinates": [23.28, 41.57]},
        },
        "dateObserved": {"type": "Property", "value": "2026-07-31T10:00:00Z"},
        "pilotCase": {"type": "Property", "value": "sandanski"},
        "pm25": {"type": "Property", "value": 12.5, "unitCode": "UGM3"},
    }
    # May still fail other SDM constraints; type itself must not be the only error.
    result = validate_entity(entity)
    assert "Entity is missing type" not in result.errors
