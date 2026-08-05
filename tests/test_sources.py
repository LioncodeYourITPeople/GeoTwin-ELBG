from datetime import UTC, datetime

import httpx
import pytest

from sources import (
    REFERENCES,
    GeoBBox,
    SourceKind,
    TimeRange,
    cams,
    check_source,
    clear_settings_cache,
    configured_sources,
    eea,
    eurostat,
    external_api_sources,
    get_reference,
    osm,
)
from sources.auth import OAuth2Token, build_private_token_header, extract_token_payload
from sources.cams.models import CamsRetrieveRequest
from sources.exceptions import SourceNotConfiguredError, SourceOperationError
from sources.health import check_all_sources


@pytest.fixture(autouse=True)
def reset_source_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAMS_API_KEY", "")
    monkeypatch.setenv("CDSE_CLIENT_ID", "")
    monkeypatch.setenv("CDSE_CLIENT_SECRET", "")
    monkeypatch.setenv("CDSE_REFRESH_TOKEN", "")
    monkeypatch.setenv("OPENEO_OIDC_CLIENT_ID", "")
    clear_settings_cache()
    yield
    clear_settings_cache()


def test_registry_covers_all_reference_categories() -> None:
    assert len(REFERENCES) >= 20
    external = external_api_sources()
    assert {ref.id for ref in external} == {
        "cams",
        "eea",
        "eurostat",
        "osm",
        "copernicus-dataspace",
        "openeo",
    }
    assert get_reference("catalog") is not None
    assert get_reference("catalog").kind == SourceKind.INFRASTRUCTURE
    assert get_reference("catalog").client_module is None
    assert get_reference("edc") is not None
    assert get_reference("edc").kind == SourceKind.INFRASTRUCTURE
    assert get_reference("edc").client_module is None
    assert get_reference("keycloak") is not None
    assert get_reference("keycloak").kind == SourceKind.INFRASTRUCTURE


def test_geo_bbox_validation() -> None:
    bbox = GeoBBox(west=23.0, south=40.0, east=25.0, north=42.0)
    assert bbox.to_stac_bbox() == [23.0, 40.0, 25.0, 42.0]
    assert bbox.to_overpass_bbox() == "40.0,23.0,42.0,25.0"

    with pytest.raises(ValueError):
        GeoBBox(west=30.0, south=40.0, east=25.0, north=42.0)


def test_time_range_iso_interval() -> None:
    time_range = TimeRange(
        start=datetime(2024, 1, 1, tzinfo=UTC),
        end=datetime(2024, 1, 2, tzinfo=UTC),
    )
    assert time_range.to_iso_interval() == "2024-01-01T00:00:00Z/2024-01-02T00:00:00Z"


def test_build_private_token_header() -> None:
    assert build_private_token_header("secret") == {"PRIVATE-TOKEN": "secret"}


def test_oauth2_token_expiry() -> None:
    token = extract_token_payload(
        {"access_token": "abc", "expires_in": 600, "token_type": "Bearer"},
    )
    assert token.access_token == "abc"
    assert token.authorization_header() == {"Authorization": "Bearer abc"}
    assert not token.is_expired


def test_configured_sources_without_credentials() -> None:
    status = configured_sources()
    assert status["eea"] is True
    assert status["eurostat"] is True
    assert status["osm"] is True
    assert status["cams"] is False
    assert status["copernicus-dataspace"] is False
    assert status["openeo"] is False


@pytest.mark.asyncio
async def test_check_source_unconfigured() -> None:
    health = await check_source("cams")
    assert health.configured is False
    assert health.reachable is None


@pytest.mark.asyncio
async def test_check_all_sources_returns_external_apis() -> None:
    results = await check_all_sources()
    assert len(results) == len(external_api_sources())


@pytest.mark.asyncio
async def test_cams_list_datasets_with_mock_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CAMS_API_KEY", "test-key")
    clear_settings_cache()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["private-token"] == "test-key"
        return httpx.Response(
            200,
            json={
                "collections": [
                    {
                        "id": "cams-global-atmospheric-composition-forecasts",
                        "title": "CAMS",
                    },
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(
        base_url="https://ads.example/api",
        transport=transport,
    )
    from sources.cams import service as cams_service

    original = cams_service.create_http_client

    def patched_create_http_client(**kwargs):  # type: ignore[no-untyped-def]
        headers = kwargs.get("headers") or {}
        client.headers.update(headers)
        return client

    cams_service.create_http_client = patched_create_http_client
    try:
        datasets = await cams_service.list_datasets()
    finally:
        cams_service.create_http_client = original
        await client.aclose()

    assert len(datasets) == 1
    assert datasets[0].id == "cams-global-atmospheric-composition-forecasts"


@pytest.mark.asyncio
async def test_eea_query_air_quality_stations_with_mock_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "AirQualityDownloadServiceEUMonitoringStations" in str(request.url)
        assert request.method == "GET"
        return httpx.Response(
            200,
            json={
                "features": [
                    {
                        "attributes": {
                            "OBJECTID": 1,
                            "AirQualityStationEoICode": "GR0240A",
                            "AQStationName": "KAVALA",
                            "CountryCode": "GR",
                            "AirQualityStation": "STA-GR0240A",
                        },
                        "geometry": {"x": 24.406, "y": 40.936},
                    },
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    from sources.eea import service as eea_service
    from sources.config import get_eea_settings

    get_eea_settings.cache_clear()
    original = eea_service.create_http_client
    eea_service.create_http_client = lambda **kwargs: client  # type: ignore[assignment]
    try:
        result = await eea_service.query_air_quality_stations(
            GeoBBox(west=24.0, south=40.5, east=25.0, north=42.0),
            countries=["GR"],
        )
    finally:
        eea_service.create_http_client = original
        await client.aclose()
        get_eea_settings.cache_clear()

    assert len(result.stations) == 1
    assert result.stations[0].station_id == "GR0240A"
    assert result.stations[0].longitude == pytest.approx(24.406)
    assert result.stations[0].latitude == pytest.approx(40.936)


@pytest.mark.asyncio
async def test_eurostat_get_dataset_with_mock_transport() -> None:
    payload = {
        "value": {"0": 1.0},
        "dimension": {
            "freq": {
                "category": {
                    "index": {"A": 0},
                    "label": {"A": "Annual"},
                },
            },
        },
        "id": ["freq"],
        "size": [1],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert "/data/DEMO" in str(request.url)
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(
        base_url="https://eurostat.example/api",
        transport=transport,
    )
    from sources.eurostat import service as eurostat_service

    original = eurostat_service.create_http_client
    eurostat_service.create_http_client = lambda **kwargs: client  # type: ignore[assignment]
    try:
        result = await eurostat_service.get_dataset("DEMO")
    finally:
        eurostat_service.create_http_client = original
        await client.aclose()

    assert result.dataset == "DEMO"
    assert result.values["0"] == 1.0


@pytest.mark.asyncio
async def test_osm_overpass_query_with_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        return httpx.Response(
            200,
            json={
                "elements": [
                    {
                        "type": "way",
                        "id": 42,
                        "tags": {"highway": "primary"},
                    },
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    from sources.osm import service as osm_service

    original = osm_service.create_http_client
    osm_service.create_http_client = lambda **kwargs: client  # type: ignore[assignment]
    try:
        result = await osm_service.overpass_query('[out:json];way["highway"];out;')
    finally:
        osm_service.create_http_client = original
        await client.aclose()

    assert len(result.elements) == 1
    assert result.elements[0].element_id == 42


def test_cams_retrieve_request_payload() -> None:
    request = CamsRetrieveRequest(
        dataset="cams-global-atmospheric-composition-forecasts",
        variable=["particulate_matter_2.5um"],
        date=["2024-01-01/2024-01-02"],
        type=["forecast"],
        leadtime_hour=["0"],
        area=[41.7, 23.0, 41.0, 25.0],
    )
    payload = request.to_ads_request()
    assert payload["variable"] == ["particulate_matter_2.5um"]
    assert payload["data_format"] == "netcdf_zip"
    assert payload["type"] == ["forecast"]
    assert payload["area"] == [41.7, 23.0, 41.0, 25.0]


def test_build_pilot_forecast_request_uses_pilot_bbox() -> None:
    from sources.cams.models import (
        build_pilot_forecast_request,
        build_pilot_meteorology_requests,
        build_pilot_pollutant_requests,
    )

    request = build_pilot_forecast_request(date="2024-06-01")
    assert request.dataset == "cams-global-atmospheric-composition-forecasts"
    assert request.area == [41.7, 23.0, 41.0, 25.0]
    assert request.type == ["forecast"]
    assert "particulate_matter_2.5um" in request.variable

    particulate, gases = build_pilot_pollutant_requests(date="2024-06-01", time="12:00")
    assert particulate.model_level is None
    assert gases.model_level == ["137"]
    assert set(particulate.variable) == {
        "particulate_matter_2.5um",
        "particulate_matter_10um",
    }
    assert set(gases.variable) == {"nitrogen_dioxide", "ozone", "sulphur_dioxide"}

    surface, humidity = build_pilot_meteorology_requests(date="2024-06-01", time="12:00")
    assert surface.model_level is None
    assert surface.pressure_level is None
    assert humidity.model_level is None
    assert humidity.pressure_level == ["1000"]
    assert set(surface.variable) == {
        "2m_temperature",
        "10m_u_component_of_wind",
        "10m_v_component_of_wind",
    }
    assert humidity.variable == ["relative_humidity"]


def test_resolve_cams_forecast_slot_clamps_unpublished_base_date() -> None:
    from sources.cams.models import resolve_cams_forecast_slot

    date_value, time_value = resolve_cams_forecast_slot(
        datetime(2026, 6, 25, 10, 0, tzinfo=UTC),
    )
    assert date_value == "2026-06-24"
    assert time_value in {"00:00", "12:00"}


def test_resolve_cams_analysis_slot_uses_latest_available_cycle() -> None:
    from sources.cams.models import resolve_cams_analysis_slot

    date_value, time_value = resolve_cams_analysis_slot(
        datetime(2024, 6, 1, 14, 30, tzinfo=UTC),
    )
    assert date_value == "2024-05-31"
    assert time_value == "12:00"


def test_resolve_cams_forecast_slot_rolls_to_previous_day() -> None:
    from sources.cams.models import resolve_cams_forecast_slot

    date_value, time_value = resolve_cams_forecast_slot(
        datetime(2024, 6, 2, 1, 0, tzinfo=UTC),
    )
    assert date_value == "2024-06-01"
    assert time_value == "12:00"


def test_resolve_cams_forecast_slot_for_date_clamps_unpublished_day() -> None:
    from sources.cams.models import resolve_cams_forecast_slot_for_date

    date_value, time_value = resolve_cams_forecast_slot_for_date(
        "2026-06-25",
        now=datetime(2026, 6, 25, 10, 0, tzinfo=UTC),
    )
    assert date_value == "2026-06-24"
    assert time_value in {"00:00", "12:00"}


def test_resolve_cams_forecast_slot_for_date_keeps_historical_day() -> None:
    from sources.cams.models import resolve_cams_forecast_slot_for_date

    date_value, time_value = resolve_cams_forecast_slot_for_date(
        "2024-06-01",
        now=datetime(2026, 6, 25, 10, 0, tzinfo=UTC),
    )
    assert date_value == "2024-06-01"
    assert time_value == "12:00"


def test_observed_at_from_request_parses_analysis_slot() -> None:
    from sources.cams.models import build_pilot_forecast_request, observed_at_from_request

    request = build_pilot_forecast_request(date="2024-06-01", time="12:00")
    observed_at = observed_at_from_request(request)
    assert observed_at == datetime(2024, 6, 1, 12, 0, tzinfo=UTC)


@pytest.mark.asyncio
async def test_cams_requires_api_key() -> None:
    with pytest.raises(SourceNotConfiguredError):
        await cams.list_datasets()


@pytest.mark.asyncio
async def test_fetch_oauth2_client_credentials_with_mock_transport() -> None:
    from sources.auth import fetch_oauth2_client_credentials

    def handler(request: httpx.Request) -> httpx.Response:
        body = request.content.decode()
        assert "grant_type=client_credentials" in body
        return httpx.Response(
            200,
            json={"access_token": "token", "expires_in": 120, "token_type": "Bearer"},
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        token = await fetch_oauth2_client_credentials(
            token_url="https://auth.example/token",
            client_id="id",
            client_secret="secret",
            client=client,
        )
    assert isinstance(token, OAuth2Token)
    assert token.access_token == "token"


def test_create_http_client_without_base_url() -> None:
    from sources.client import create_http_client

    client = create_http_client(timeout=5.0)
    try:
        assert client.base_url == httpx.URL("")
    finally:
        import asyncio

        asyncio.run(client.aclose())
