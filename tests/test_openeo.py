from datetime import UTC, datetime, timedelta

import httpx
import pytest

from sources.auth import OAuth2Token
from sources.health import clear_settings_cache
from sources.exceptions import SourceNotConfiguredError
from sources.models import GeoBBox
from sources.openeo.graphs import build_indicator_graph
from sources.openeo.models import OpenEoProcessGraph
from sources.openeo.service import (
    create_batch_job,
    get_job,
    list_job_results,
    poll_job_until_done,
)


@pytest.fixture(autouse=True)
def reset_openeo_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CDSE_CLIENT_ID", "")
    monkeypatch.setenv("CDSE_CLIENT_SECRET", "")
    monkeypatch.setenv("CDSE_REFRESH_TOKEN", "")
    monkeypatch.setenv("OPENEO_OIDC_CLIENT_ID", "")
    clear_settings_cache()
    yield
    clear_settings_cache()


@pytest.fixture
def mock_token(monkeypatch: pytest.MonkeyPatch) -> OAuth2Token:
    token = OAuth2Token(
        access_token="token",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
        token_type="Bearer",
    )

    async def _fake_token(*args: object, **kwargs: object) -> OAuth2Token:
        return token

    monkeypatch.setenv("CDSE_CLIENT_ID", "id")
    monkeypatch.setenv("CDSE_CLIENT_SECRET", "secret")
    clear_settings_cache()
    from sources.openeo import service as openeo_service

    monkeypatch.setattr(openeo_service, "get_access_token", _fake_token)
    return token


def test_build_ndvi_graph_contains_expected_nodes() -> None:
    bbox = GeoBBox(west=24.55, south=41.05, east=24.85, north=41.25)
    graph = build_indicator_graph("ndvi", bbox, composite_days=14)
    nodes = graph.graph
    assert "load" in nodes
    assert nodes["load"]["process_id"] == "load_collection"
    assert "export" in nodes
    assert nodes["export"]["process_id"] == "save_result"


def test_build_indicator_graph_rejects_unknown() -> None:
    bbox = GeoBBox(west=24.55, south=41.05, east=24.85, north=41.25)
    with pytest.raises(ValueError, match="Unknown indicator"):
        build_indicator_graph("unknown", bbox)


def test_process_graph_wraps_nodes() -> None:
    graph = OpenEoProcessGraph(graph={"load": {"process_id": "load_collection", "arguments": {}}})
    payload = graph.to_payload()
    assert "process_graph" in payload
    assert "load" in payload["process_graph"]


def test_openeo_authorization_header_uses_oidc_prefix() -> None:
    from sources.openeo.service import openeo_authorization_header

    token = OAuth2Token(
        access_token="access-token",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    headers = openeo_authorization_header(token, provider_id="CDSE")
    assert headers["Authorization"] == "Bearer oidc/CDSE/access-token"


@pytest.mark.asyncio
async def test_create_batch_job_with_mock_transport(mock_token: OAuth2Token) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/jobs" and request.method == "POST":
            return httpx.Response(
                201,
                headers={"OpenEO-Identifier": "job-1"},
                content=b"",
            )
        if request.url.path == "/jobs/job-1" and request.method == "GET":
            return httpx.Response(200, json={"id": "job-1", "status": "created"})
        if request.url.path == "/jobs/job-1/results" and request.method == "POST":
            return httpx.Response(202, json={})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(base_url="https://openeo.example", transport=transport)
    from sources.openeo import service as openeo_service

    original = openeo_service.create_http_client
    openeo_service.create_http_client = lambda **kwargs: client  # type: ignore[assignment]
    try:
        job = await create_batch_job(
            OpenEoProcessGraph(graph={"load": {"process_id": "load_collection", "arguments": {}}}),
            title="test",
        )
    finally:
        openeo_service.create_http_client = original
        await client.aclose()

    assert job.job_id == "job-1"


@pytest.mark.asyncio
async def test_poll_job_until_done_with_mock_transport(mock_token: OAuth2Token) -> None:
    from sources.openeo import service as openeo_service
    from sources.openeo.models import OpenEoJob

    statuses = iter(["running", "finished"])

    async def _fake_get_job(job_id: str, *, settings: object = None) -> OpenEoJob:
        return OpenEoJob(job_id=job_id, status=next(statuses))

    original = openeo_service.get_job
    openeo_service.get_job = _fake_get_job  # type: ignore[assignment]
    try:
        job = await poll_job_until_done("job-1", interval=0.01, timeout=5.0)
    finally:
        openeo_service.get_job = original

    assert job.status == "finished"


@pytest.mark.asyncio
async def test_list_job_results_parses_assets(mock_token: OAuth2Token) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/jobs/job-1/results":
            return httpx.Response(
                200,
                json={
                    "assets": {
                        "export.tif": {
                            "href": "https://download.example/export.tif",
                            "type": "image/tiff",
                        },
                    },
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(base_url="https://openeo.example", transport=transport)
    from sources.openeo import service as openeo_service

    original = openeo_service.create_http_client
    openeo_service.create_http_client = lambda **kwargs: client  # type: ignore[assignment]
    try:
        results = await list_job_results("job-1")
    finally:
        openeo_service.create_http_client = original
        await client.aclose()

    assert len(results.assets) == 1
    assert results.assets[0].href.endswith("export.tif")


@pytest.mark.asyncio
async def test_openeo_requires_credentials() -> None:
    with pytest.raises(SourceNotConfiguredError):
        await get_job("job-1")


def test_openeo_base_url_defaults_to_api_path() -> None:
    from sources.config import OpenEoSettings

    settings = OpenEoSettings(_env_file=None)
    assert settings.base_url == "https://openeo.dataspace.copernicus.eu/openeo/1.0"


def test_openeo_base_url_normalizes_cdse_host() -> None:
    from sources.config import OpenEoSettings

    settings = OpenEoSettings(
        _env_file=None,
        base_url="https://openeo.dataspace.copernicus.eu",
    )
    assert settings.base_url == "https://openeo.dataspace.copernicus.eu/openeo/1.0"


@pytest.mark.asyncio
async def test_ping_openeo_with_mock_transport(mock_token: OAuth2Token) -> None:
    from sources.openeo.service import ping_openeo

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path in {"/", "/openeo/1.0", "/openeo/1.0/"}:
            return httpx.Response(200, json={"api_version": "1.0"})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    from sources.openeo import service as openeo_service

    original = openeo_service.create_http_client

    def make_client(**kwargs: object) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url="https://openeo.dataspace.copernicus.eu/openeo/1.0",
            transport=transport,
        )

    openeo_service.create_http_client = make_client  # type: ignore[assignment]
    try:
        await ping_openeo()
    finally:
        openeo_service.create_http_client = original
