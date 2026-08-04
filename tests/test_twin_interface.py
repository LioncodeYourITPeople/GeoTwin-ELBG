"""Twin Manager interface: GET /api/twin and health contract."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.twin_descriptor import TWIN_API_VERSION, TWIN_CAPABILITIES, TWIN_ID, TWIN_NAME


def test_api_twin_self_description():
    client = TestClient(app)
    response = client.get("/api/twin")
    assert response.status_code == 200
    payload = response.json()
    assert payload["apiVersion"] == TWIN_API_VERSION
    assert payload["id"] == TWIN_ID
    assert payload["name"] == TWIN_NAME
    assert isinstance(payload["capabilities"], list)
    assert payload["capabilities"] == list(TWIN_CAPABILITIES)
    assert {c for c in ("health", "platform", "sources", "pipelines", "ngsi-ld")} <= set(
        payload["capabilities"]
    )
    assert len(payload["pilots"]) >= 1
    assert payload["pilots"][0]["id"]
    assert len(payload["pilots"][0]["bbox"]) == 4
    assert payload["auth"]["type"] == "oidc"
    assert payload["auth"]["issuerUrls"]
    assert payload["entityTypes"]
    assert payload["links"]["health"] == "/health"
    assert payload["links"]["openapi"] == "/openapi.json"


def test_health_status_is_ok_or_degraded_for_manager():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] in {"ok", "degraded", "error"}
    assert "checks" in payload
    assert "postgres" in payload["checks"]
    assert "broker" in payload["checks"]
    assert "objectStore" in payload["checks"]
    assert "catalog" in payload["checks"]
