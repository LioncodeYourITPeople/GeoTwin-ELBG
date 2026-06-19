import pytest

from broker.config import ScorpioSettings, build_json_ld_link_header, get_broker_settings
from broker.schemas import EntityQuery
from broker.service import broker_is_configured


def test_broker_settings_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SCORPIO_URL", "http://scorpio:9090")
    monkeypatch.setenv("SCORPIO_ENABLED", "true")
    get_broker_settings.cache_clear()
    settings = ScorpioSettings()
    assert settings.scorpio_url == "http://scorpio:9090"
    assert settings.api_base_url == "http://scorpio:9090/ngsi-ld/v1"
    assert settings.is_configured
    get_broker_settings.cache_clear()


def test_broker_is_configured_false_when_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SCORPIO_ENABLED", "false")
    get_broker_settings.cache_clear()
    settings = ScorpioSettings()
    assert not broker_is_configured(settings)
    get_broker_settings.cache_clear()


def test_entity_query_to_params() -> None:
    query = EntityQuery(type="AirQualityObserved", limit=5, offset=10)
    assert query.to_params() == {
        "type": "AirQualityObserved",
        "limit": 5,
        "offset": 10,
    }


def test_build_json_ld_link_header() -> None:
    headers = build_json_ld_link_header("https://uri.etsi.org/ngsi-ld/default-context.jsonld")
    assert "Link" in headers
    assert "default-context.jsonld" in headers["Link"]
