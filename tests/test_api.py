from fastapi.testclient import TestClient

from app.main import app


def test_health_check():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] in {"ok", "unavailable"}
    assert payload["garage"] in {"ok", "unavailable", "not_configured"}
    assert payload["scorpio"] in {"ok", "unavailable", "not_configured"}
    assert isinstance(payload["sources"], list)
    assert len(payload["sources"]) == 5
    assert payload["sources"][0]["source_id"]
    assert payload["ckan"] in {"ok", "unavailable", "not_configured"}
    assert payload["edc"] in {"ok", "unavailable", "not_configured"}


def test_me_requires_authentication():
    client = TestClient(app)
    response = client.get("/api/me")
    assert response.status_code == 401
