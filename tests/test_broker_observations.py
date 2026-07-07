"""Tests for flattened observation rows."""

from __future__ import annotations

from datetime import UTC, datetime

from broker.observations import flatten_observation
from db.models.ngsi_history import NgsiObservationHistory


def test_flatten_air_quality_observation() -> None:
    observed_at = datetime(2026, 6, 19, 10, 0, tzinfo=UTC)
    row = NgsiObservationHistory(
        observed_at=observed_at,
        id=42,
        entity_id="urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001",
        entity_type="AirQualityObserved",
        source="notification",
        created_at=observed_at,
        payload={
            "id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001",
            "type": "AirQualityObserved",
            "dateObserved": {"type": "Property", "value": "2026-06-19T10:00:00Z"},
            "pm25": {"type": "Property", "value": 18.4},
            "no2": {"type": "Property", "value": 22.5},
            "airQualityIndex": {"type": "Property", "value": 42},
            "pilotCase": {"type": "Property", "value": "nestos"},
            "municipality": {"type": "Property", "value": "Nestos"},
            "dataSource": {"type": "Property", "value": "CAMS"},
            "isForecast": {"type": "Property", "value": False},
        },
    )

    flat = flatten_observation(row)
    assert flat["pilot_case"] == "nestos"
    assert flat["pm25"] == 18.4
    assert flat["no2"] == 22.5
    assert flat["air_quality_index"] == 42.0
    assert flat["is_forecast"] is False
    assert flat["data_source"] == "CAMS"
