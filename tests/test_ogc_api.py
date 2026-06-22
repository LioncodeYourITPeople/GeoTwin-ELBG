from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from catalog.ogc import load_ogc_registry


def test_ogc_layers_public_list():
    client = TestClient(app)
    response = client.get("/api/open/ogc/layers")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1
    assert payload["workspace"] == "geotwin"
    assert any(item["service"] == "wms" for item in payload["items"])


def test_ogc_layers_group_filter():
    client = TestClient(app)
    response = client.get("/api/open/ogc/layers", params={"group": "reference"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1
    assert all(item["group"] == "reference" for item in payload["items"])


def test_ogc_registry_yaml_loads():
    registry = load_ogc_registry()
    assert registry.workspace == "geotwin"
    assert len(registry.layers) >= 8
    layer_ids = {layer.id for layer in registry.layers}
    assert "nestos_landuse" in layer_ids
    assert "poi_vulnerability" in layer_ids


def test_ogc_authenticated_mirror():
    client = TestClient(app)
    response = client.get("/api/ogc/layers")
    assert response.status_code == 200
    assert response.json()["total"] >= 1
