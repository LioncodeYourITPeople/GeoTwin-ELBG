"""Tests for facility alert overlay join helpers."""

from __future__ import annotations

from map.facility_alerts import enrich_facility_features_with_alerts


def test_enrich_facility_features_with_alerts_same_pilot() -> None:
    collection = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [24.7, 40.9]},
                "properties": {
                    "pilot_region": "nestos",
                    "entity_id": "urn:ngsi-ld:PointOfInterest:GeoTwin:local:school-1",
                    "vulnerability_score": 0.65,
                },
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [23.3, 41.5]},
                "properties": {
                    "pilot_region": "sandanski",
                    "entity_id": "urn:ngsi-ld:PointOfInterest:GeoTwin:local:hospital-1",
                    "vulnerability_score": 0.85,
                },
            },
        ],
    }
    alerts = [
        {
            "pilot_case": "nestos",
            "entity_id": "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-nestos",
            "pollutant": "pm25",
            "risk_level": "high",
            "value": 48.0,
            "threshold": 35.0,
            "source": "ml-inference-alert",
            "observed_at": "2026-07-17T06:00:00+00:00",
            "origin_pilot": "nestos",
            "federation_kind": "local",
        },
    ]

    enriched = enrich_facility_features_with_alerts(collection, alerts)
    nestos, sandanski = enriched["features"]
    assert nestos["properties"]["alert_active"] is True
    assert nestos["properties"]["alert_pollutant"] == "pm25"
    assert nestos["properties"]["alert_value"] == 48.0
    assert nestos["properties"]["alert_federation_kind"] == "local"
    assert nestos["properties"]["alert_origin_pilot"] == "nestos"
    assert sandanski["properties"]["alert_active"] is False
    assert "alert_pollutant" not in sandanski["properties"]


def test_enrich_facility_features_with_federated_alert() -> None:
    collection = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [23.3, 41.5]},
                "properties": {
                    "pilot_region": "sandanski",
                    "entity_id": "urn:ngsi-ld:PointOfInterest:GeoTwin:local:hospital-1",
                    "vulnerability_score": 0.85,
                },
            },
        ],
    }
    alerts = [
        {
            "pilot_case": "sandanski",
            "origin_pilot": "nestos",
            "federation_kind": "federated",
            "entity_id": (
                "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
                "alert-federated-nestos-to-sandanski"
            ),
            "pollutant": "pm25",
            "risk_level": "high",
            "value": 48.0,
            "threshold": 35.0,
            "source": "ml-inference-alert-federated",
            "observed_at": "2026-07-17T06:00:00+00:00",
        },
    ]

    enriched = enrich_facility_features_with_alerts(collection, alerts)
    (sandanski_feature,) = enriched["features"]
    props = sandanski_feature["properties"]
    assert props["alert_active"] is True
    assert props["alert_federation_kind"] == "federated"
    assert props["alert_origin_pilot"] == "nestos"
    assert "federated" in props["alert_entity_id"]
