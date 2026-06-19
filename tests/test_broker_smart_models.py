import pytest

from broker.config import get_broker_settings
from broker.context import ENTITY_TYPE_AIR_QUALITY, FIWARE_ENVIRONMENT_CONTEXT
from broker.smart_models import (
    build_air_quality_observed,
    geotwin_demo_entities,
)
from broker.subscriptions import build_entity_subscription, geotwin_subscription_payloads


def test_build_air_quality_observed_matches_smart_data_model() -> None:
    entity = build_air_quality_observed(
        "nestos-aq-001",
        municipality="Nestos",
        coordinates=(24.692, 41.129),
        pm25=18.4,
        air_quality_index=42,
    )

    assert entity["type"] == ENTITY_TYPE_AIR_QUALITY
    assert entity["id"] == "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001"
    assert entity["location"]["type"] == "GeoProperty"
    assert entity["pm25"]["type"] == "Property"
    assert entity["pm25"]["unitCode"] == "UGM3"


def test_geotwin_demo_entities_cover_pilot_municipalities() -> None:
    entities = geotwin_demo_entities()
    assert len(entities) == 6
    municipalities = {
        entity["municipality"]["value"]
        for entity in entities
        if "municipality" in entity
    }
    assert municipalities == {"Nestos", "Sandanski"}


def test_subscription_payloads_target_all_geotwin_types() -> None:
    payloads = geotwin_subscription_payloads(
        "http://localhost:8000/api/ngsi-ld/notifications",
    )
    assert len(payloads) == 3
    endpoint = payloads[0]["notification"]["endpoint"]
    assert endpoint["uri"].endswith("/api/ngsi-ld/notifications")
    assert endpoint["accept"] == "application/json"


def test_build_entity_subscription_uses_callback_url() -> None:
    payload = build_entity_subscription(
        ENTITY_TYPE_AIR_QUALITY,
        "http://host.docker.internal:8000/api/ngsi-ld/notifications",
    )
    assert (
        payload["notification"]["endpoint"]["uri"]
        == "http://host.docker.internal:8000/api/ngsi-ld/notifications"
    )


def test_fiware_environment_context_url() -> None:
    assert "dataModel.Environment" in FIWARE_ENVIRONMENT_CONTEXT
