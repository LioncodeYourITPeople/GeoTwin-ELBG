"""Critical-route smoke via FastAPI TestClient (runs in CI without a live server)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_fast_liveness():
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["catalog"] == "ok"
    assert payload["map_layers"] == "ok"
    assert payload.get("sources_probed") is False


def test_catalog_datasets_list():
    response = client.get("/api/catalog/datasets")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1
    assert len(payload["items"]) >= 1


def test_open_map_layers():
    response = client.get("/api/open/map/layers")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1


def test_open_ldes_index():
    response = client.get("/api/open/ldes")
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, dict)
    assert payload


def test_catalog_jsonld_export():
    response = client.get("/catalog.jsonld")
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, dict)
    assert payload
