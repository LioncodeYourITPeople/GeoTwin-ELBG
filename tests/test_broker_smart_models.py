import pytest

from broker.config import get_broker_settings
from broker.context import ENTITY_TYPE_AIR_QUALITY, FIWARE_ENVIRONMENT_CONTEXT
from broker.extensions import CountryCode, DataSource, PilotCase
from broker.json_ld import attach_json_ld_context, compose_context
from broker.smart_models import (
    build_air_quality_observed,
    build_point_of_interest,
    build_weather_observed,
    geotwin_demo_entities,
)
from broker.subscriptions import build_entity_subscription, geotwin_subscription_payloads


@pytest.fixture(autouse=True)
def _inline_broker_context(monkeypatch: pytest.MonkeyPatch):
    """Default tests to inline @context; local .env may enable remote FIWARE URLs."""
    monkeypatch.setenv("SCORPIO_USE_REMOTE_CONTEXT", "false")
    get_broker_settings.cache_clear()
    yield
    get_broker_settings.cache_clear()


def test_build_air_quality_observed_matches_smart_data_model() -> None:
    entity = build_air_quality_observed(
        "nestos-aq-001",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        data_source=DataSource.CAMS,
        coordinates=(24.692, 41.129),
        pm25=18.4,
        air_quality_index=42,
        o3=48.0,
        so2=6.2,
    )

    assert entity["type"] == ENTITY_TYPE_AIR_QUALITY
    assert entity["id"] == "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:nestos-aq-001"
    assert entity["location"]["type"] == "GeoProperty"
    assert entity["pm25"]["type"] == "Property"
    assert entity["pm25"]["unitCode"] == "UGM3"
    assert entity["pilotCase"]["value"] == "nestos"
    assert entity["o3"]["value"] == 48.0


def test_build_weather_observed_includes_cross_border_attrs() -> None:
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

    assert entity["type"] == "WeatherObserved"
    assert entity["temperature"]["unitCode"] == "CEL"
    assert entity["countryCode"]["value"] == "GR"


def test_build_point_of_interest_includes_vulnerability_score() -> None:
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

    assert entity["type"] == "PointOfInterest"
    assert entity["facilityType"]["value"] == "school"
    assert entity["vulnerabilityScore"]["value"] == 0.72


def test_geotwin_demo_entities_cover_pilot_municipalities() -> None:
    entities = geotwin_demo_entities()
    assert len(entities) == 6
    municipalities = {
        entity["municipality"]["value"]
        for entity in entities
        if "municipality" in entity
    }
    assert municipalities == {"Nestos", "Sandanski"}
    pilot_cases = {entity["pilotCase"]["value"] for entity in entities}
    assert pilot_cases == {"nestos", "sandanski"}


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
        "http://localhost:8000/api/ngsi-ld/notifications",
    )
    assert payload["entities"] == [{"type": ENTITY_TYPE_AIR_QUALITY}]
    assert payload["notification"]["endpoint"]["uri"].endswith(
        "/api/ngsi-ld/notifications",
    )


def test_compose_context_includes_fiware_and_geotwin_terms() -> None:
    context = compose_context(ENTITY_TYPE_AIR_QUALITY)
    assert isinstance(context, dict)
    assert context["pm25"] == "https://uri.fiware.org/ns/dataModel#pm25"
    assert context["municipality"] == "https://geotwin-elbg.example/ns#municipality"
    assert context["Property"] == "https://uri.etsi.org/ngsi-ld/Property"


def test_compose_context_uses_remote_url_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SCORPIO_USE_REMOTE_CONTEXT", "true")
    get_broker_settings.cache_clear()

    context = compose_context(ENTITY_TYPE_AIR_QUALITY)
    get_broker_settings.cache_clear()

    assert isinstance(context, list)
    assert context[0] == FIWARE_ENVIRONMENT_CONTEXT
    assert context[1]["pm25"] == "https://uri.fiware.org/ns/dataModel#pm25"


def test_attach_json_ld_context_composes_per_entity_type() -> None:
    document = attach_json_ld_context(
        {"id": "urn:ngsi-ld:AirQualityObserved:1", "type": "AirQualityObserved"},
    )
    assert "pm25" in document["@context"]
    assert "municipality" in document["@context"]


def test_attach_json_ld_context_preserves_existing_context() -> None:
    document = attach_json_ld_context(
        {
            "@context": {"Property": "https://example.com/Property"},
            "type": "Subscription",
        },
    )
    assert document["@context"] == {"Property": "https://example.com/Property"}
