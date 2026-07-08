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


@pytest.mark.asyncio
async def test_query_entities_wraps_transport_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import httpx

    from broker.exceptions import BrokerOperationError
    from broker.service import query_entities

    settings = ScorpioSettings.model_construct(
        scorpio_enabled=True,
        scorpio_url="http://scorpio:9090",
        scorpio_timeout=10.0,
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.RemoteProtocolError("Server disconnected without sending a response.")

    transport = httpx.MockTransport(handler)

    def fake_client(_cfg: ScorpioSettings | None = None) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=settings.api_base_url,
            timeout=settings.scorpio_timeout,
            headers={"Accept": "application/ld+json"},
            transport=transport,
        )

    monkeypatch.setattr("broker.service.create_http_client", fake_client)

    with pytest.raises(BrokerOperationError, match="Server disconnected"):
        await query_entities(settings=settings)
