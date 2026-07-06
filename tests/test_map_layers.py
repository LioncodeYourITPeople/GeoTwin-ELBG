"""Tests for native map layer API and registry."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from catalog.map_layers import get_map_layer, load_map_registry


def test_map_layers_public_list():
    client = TestClient(app)
    response = client.get("/api/open/map/layers")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1
    assert any(item["kind"] == "vector_reference" for item in payload["items"])


def test_map_layers_group_filter():
    client = TestClient(app)
    response = client.get("/api/open/map/layers", params={"group": "reference"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1
    assert all(item["group"] == "reference" for item in payload["items"])


def test_map_registry_yaml_loads():
    registry = load_map_registry()
    assert len(registry.layers) >= 8
    layer_ids = {layer.id for layer in registry.layers}
    assert "nestos_landuse" in layer_ids
    assert "poi_vulnerability" in layer_ids


def test_get_map_layer_returns_vector_metadata():
    layer = get_map_layer("nestos_landuse")
    assert layer is not None
    assert layer.kind == "vector_reference"
    assert layer.geometry == "polygon"


def test_map_vector_unknown_layer_returns_404():
    client = TestClient(app)
    response = client.get("/api/open/map/vectors/does-not-exist")
    assert response.status_code == 404


def test_map_raster_tile_unknown_layer_returns_404(monkeypatch: pytest.MonkeyPatch):
    async def fake_get_raster_layer(_session, _layer_id: int):
        return None

    monkeypatch.setattr("app.routers.map.get_raster_layer", fake_get_raster_layer)
    client = TestClient(app)
    response = client.get("/api/open/map/raster/999999/tiles/10/500/300.png")
    assert response.status_code == 404


def test_health_reports_map_layers():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json().get("map_layers") == "ok"
