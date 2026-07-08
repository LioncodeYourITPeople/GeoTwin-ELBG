from __future__ import annotations

import io
import zipfile

import httpx
import pytest

from sources.cams.models import CamsRetrieveRequest, build_pilot_forecast_request
from sources.cams.parser import parse_pilot_observations
from sources.cams.service import (
    download_task,
    retrieve_bytes,
    submit_retrieve,
    wait_for_task,
)
from sources.exceptions import SourceOperationError
from sources.health import clear_settings_cache


@pytest.fixture(autouse=True)
def reset_source_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAMS_API_KEY", "")
    clear_settings_cache()
    yield
    clear_settings_cache()


def _build_sample_netcdf() -> bytes:
    import os
    import tempfile

    import netCDF4
    import numpy as np

    with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as handle:
        path = handle.name

    dataset = netCDF4.Dataset(path, mode="w")
    dataset.createDimension("lat", 3)
    dataset.createDimension("lon", 3)
    latitudes = dataset.createVariable("latitude", "f4", ("lat",))
    longitudes = dataset.createVariable("longitude", "f4", ("lon",))
    latitudes[:] = np.array([41.0, 41.3, 41.6], dtype="f4")
    longitudes[:] = np.array([23.0, 24.0, 25.0], dtype="f4")

    for variable_name, value in (
        ("pm2p5", 18.4),
        ("pm10", 28.0),
        ("no2", 22.5),
        ("go3", 48.0),
        ("so2", 6.2),
    ):
        variable = dataset.createVariable(variable_name, "f4", ("lat", "lon"))
        variable[:, :] = value

    dataset.close()

    with open(path, "rb") as handle:
        netcdf_bytes = handle.read()
    os.unlink(path)

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, mode="w") as zf:
        zf.writestr("sample.nc", netcdf_bytes)
    return archive.getvalue()


@pytest.mark.asyncio
async def test_cams_retrieve_workflow_with_mock_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CAMS_API_KEY", "12345:test-token")
    clear_settings_cache()

    netcdf_zip = _build_sample_netcdf()
    task_state = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["private-token"] == "test-token"
        if (
            request.method == "POST"
            and request.url.path.endswith("/cams-global-atmospheric-composition-forecasts/execution")
        ):
            return httpx.Response(
                200,
                json={
                    "status": "accepted",
                    "jobID": "task-123",
                    "links": [
                        {
                            "rel": "monitor",
                            "href": "https://ads.example/api/retrieve/v1/jobs/task-123",
                        },
                    ],
                },
            )
        if request.method == "GET" and request.url.path.endswith("/jobs/task-123/results"):
            return httpx.Response(
                200,
                json={
                    "asset": {
                        "value": {
                            "href": "https://ads.example/api/download/task-123.zip",
                        },
                    },
                },
            )
        if request.method == "GET" and request.url.path.endswith("/jobs/task-123"):
            task_state["count"] += 1
            if task_state["count"] == 1:
                return httpx.Response(200, json={"status": "running", "jobID": "task-123"})
            return httpx.Response(200, json={"status": "successful", "jobID": "task-123"})
        if request.url.path.endswith("/download/task-123.zip"):
            return httpx.Response(200, content=netcdf_zip)
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(handler)

    from sources.cams import service as cams_service

    original = cams_service.create_http_client

    def patched_create_http_client(**kwargs):  # type: ignore[no-untyped-def]
        headers = kwargs.get("headers") or {}
        return httpx.AsyncClient(
            base_url=kwargs.get("base_url") or "https://ads.example/api",
            transport=transport,
            headers=headers,
            timeout=kwargs.get("timeout", 30.0),
        )

    cams_service.create_http_client = patched_create_http_client
    try:
        request = build_pilot_forecast_request(date="2024-06-01")
        submitted = await submit_retrieve(request)
        assert submitted.task_id == "task-123"

        completed = await wait_for_task(
            submitted.task_id,
            poll_interval=0.01,
            timeout=1.0,
        )
        assert completed.state == "successful"

        payload = await download_task(completed)
        observations = parse_pilot_observations(payload)
        assert len(observations) == 2
        assert observations[0].site_id == "nestos-aq-001"
        assert observations[0].pm25 == pytest.approx(18.4)
        assert observations[1].site_id == "sandanski-aq-001"

        full_payload = await retrieve_bytes(
            request,
            poll_interval=0.01,
            timeout=1.0,
        )
        assert full_payload.startswith(b"PK\x03\x04")
    finally:
        cams_service.create_http_client = original


@pytest.mark.asyncio
async def test_wait_for_task_uses_grace_poll_after_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CAMS_API_KEY", "test-token")
    clear_settings_cache()

    task_state = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path.endswith("/jobs/task-456"):
            task_state["count"] += 1
            if task_state["count"] <= 2:
                return httpx.Response(200, json={"status": "running", "jobID": "task-456"})
            return httpx.Response(200, json={"status": "successful", "jobID": "task-456"})
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(handler)

    from sources.cams import service as cams_service

    original = cams_service.create_http_client

    def patched_create_http_client(**kwargs):  # type: ignore[no-untyped-def]
        return httpx.AsyncClient(
            base_url=kwargs.get("base_url") or "https://ads.example/api",
            transport=transport,
            headers=kwargs.get("headers") or {},
            timeout=kwargs.get("timeout", 30.0),
        )

    cams_service.create_http_client = patched_create_http_client
    try:
        completed = await wait_for_task(
            "task-456",
            poll_interval=0.01,
            timeout=0.05,
            grace_polls=2,
        )
        assert completed.state == "successful"
        assert task_state["count"] >= 3
    finally:
        cams_service.create_http_client = original


@pytest.mark.asyncio
async def test_cams_license_error_is_actionable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAMS_API_KEY", "test-token")
    clear_settings_cache()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="You must accept the licence for this dataset")

    transport = httpx.MockTransport(handler)

    from sources.cams import service as cams_service

    original = cams_service.create_http_client

    def patched_create_http_client(**kwargs):  # type: ignore[no-untyped-def]
        return httpx.AsyncClient(
            base_url=kwargs.get("base_url") or "https://ads.example/api",
            transport=transport,
            headers=kwargs.get("headers") or {},
            timeout=kwargs.get("timeout", 30.0),
        )

    cams_service.create_http_client = patched_create_http_client
    try:
        with pytest.raises(SourceOperationError, match="licence not accepted"):
            await submit_retrieve(
                CamsRetrieveRequest(
                    dataset="cams-global-atmospheric-composition-forecasts",
                    variable=["particulate_matter_2.5um"],
                    date=["2024-06-01"],
                ),
            )
    finally:
        cams_service.create_http_client = original


def test_parse_pilot_observations_reads_zip_netcdf() -> None:
    observations = parse_pilot_observations(_build_sample_netcdf())
    nestos = next(item for item in observations if item.site_id == "nestos-aq-001")
    assert nestos.pm25 == pytest.approx(18.4)
    assert nestos.pm10 == pytest.approx(28.0)
    assert nestos.no2 == pytest.approx(22.5)


def _build_sample_netcdf_with_units(units: str) -> bytes:
    import os
    import tempfile

    import netCDF4
    import numpy as np

    with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as handle:
        path = handle.name

    dataset = netCDF4.Dataset(path, mode="w")
    dataset.createDimension("lat", 3)
    dataset.createDimension("lon", 3)
    latitudes = dataset.createVariable("latitude", "f4", ("lat",))
    longitudes = dataset.createVariable("longitude", "f4", ("lon",))
    latitudes[:] = np.array([41.0, 41.3, 41.6], dtype="f4")
    longitudes[:] = np.array([23.0, 24.0, 25.0], dtype="f4")

    # 18.4 ug/m3 expressed in kg/m3.
    for variable_name, value in (("pm2p5", 1.84e-8), ("pm10", 2.8e-8)):
        variable = dataset.createVariable(variable_name, "f8", ("lat", "lon"))
        variable[:, :] = value
        variable.units = units

    dataset.close()
    with open(path, "rb") as handle:
        netcdf_bytes = handle.read()
    os.unlink(path)

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, mode="w") as zf:
        zf.writestr("sample.nc", netcdf_bytes)
    return archive.getvalue()


def test_parse_pilot_observations_converts_kg_per_m3_to_ugm3() -> None:
    observations = parse_pilot_observations(_build_sample_netcdf_with_units("kg m**-3"))
    nestos = next(item for item in observations if item.site_id == "nestos-aq-001")
    assert nestos.pm25 == pytest.approx(18.4)
    assert nestos.pm10 == pytest.approx(28.0)


def _build_sample_gas_netcdf_with_mixing_ratio() -> bytes:
    import os
    import tempfile

    import netCDF4
    import numpy as np

    with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as handle:
        path = handle.name

    dataset = netCDF4.Dataset(path, mode="w")
    dataset.createDimension("forecast_period", 1)
    dataset.createDimension("forecast_reference_time", 1)
    dataset.createDimension("model_level", 1)
    dataset.createDimension("lat", 3)
    dataset.createDimension("lon", 3)
    latitudes = dataset.createVariable("latitude", "f4", ("lat",))
    longitudes = dataset.createVariable("longitude", "f4", ("lon",))
    latitudes[:] = np.array([41.0, 41.3, 41.6], dtype="f4")
    longitudes[:] = np.array([23.0, 24.0, 25.0], dtype="f4")

    # ~0.71 ug/m3 NO2 at surface: 5.803487e-10 kg/kg * 1.225 * 1e9
    no2 = dataset.createVariable("no2", "f8", ("forecast_period", "forecast_reference_time", "model_level", "lat", "lon"))
    no2[:, :, :, :, :] = 5.803487e-10
    no2.units = "kg kg**-1"

    dataset.close()
    with open(path, "rb") as handle:
        netcdf_bytes = handle.read()
    os.unlink(path)

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, mode="w") as zf:
        zf.writestr("sample.nc", netcdf_bytes)
    return archive.getvalue()


def test_parse_pilot_observations_converts_mixing_ratio_to_ugm3() -> None:
    observations = parse_pilot_observations(_build_sample_gas_netcdf_with_mixing_ratio())
    nestos = next(item for item in observations if item.site_id == "nestos-aq-001")
    assert nestos.no2 == pytest.approx(0.711, rel=1e-3)
