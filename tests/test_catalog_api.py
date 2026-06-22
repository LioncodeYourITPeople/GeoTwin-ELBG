from __future__ import annotations

from fastapi.testclient import TestClient

from app.dependencies.roles import RequireAuthenticated
from app.main import app
from auth.models import User


def _override_user(*roles: str):
    user = User(sub="test-user", username="tester", roles=frozenset(roles))

    def dependency() -> User:
        return user

    return dependency


def test_catalog_datasets_public_list():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 6
    assert len(payload["items"]) == 6
    first = payload["items"][0]
    assert first["id"]
    assert first["title"]
    assert first["upstream_source"]
    assert first["license_id"]
    assert first["distributions"]


def test_catalog_dataset_public_detail():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets/geotwin-cams-air-quality")
    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == "geotwin-cams-air-quality"
    assert payload["accrual_periodicity"] == "PT6H"
    assert len(payload["distributions"]) >= 1
    assert all(dist["url"].startswith("http") for dist in payload["distributions"])


def test_catalog_search_query():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets", params={"q": "CAMS"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1
    assert all("cams" in item["id"].lower() or "cams" in item["title"].lower() for item in payload["items"])


def test_catalog_theme_filter():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets", params={"theme": "ENV"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1
    assert all("ENV" in item["themes"] for item in payload["items"])


def test_catalog_jsonld_export():
    client = TestClient(app)
    response = client.get("/catalog.jsonld")
    assert response.status_code == 200
    payload = response.json()
    assert payload["@type"] == "dcat:Catalog"
    assert payload["dct:conformsTo"]
    assert len(payload["dcat:dataset"]) == 6


def test_catalog_rdf_export():
    client = TestClient(app)
    response = client.get("/catalog.rdf")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/ld+json")


def test_catalog_all_requires_auth():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets/all")
    assert response.status_code == 401


def test_catalog_all_for_authenticated_user():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/catalog/datasets/all")
        assert response.status_code == 200
        payload = response.json()
        assert payload["total"] == 6
    finally:
        app.dependency_overrides.clear()


def test_health_includes_catalog_status():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["catalog"] == "ok"


def test_open_entities_endpoint_is_public():
    client = TestClient(app)
    response = client.get("/api/open/ngsi-ld/entities")
    assert response.status_code != 401


def test_catalog_distribution_urls_point_to_public_endpoints():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets/geotwin-cams-air-quality")
    assert response.status_code == 200
    urls = {item["id"]: item["url"] for item in response.json()["distributions"]}
    assert urls["cams-garage-sidecars"].endswith("/sidecars")
    assert urls["cams-api-history"].startswith("http://localhost:8000/api/open/")
    assert "entity_type=AirQualityObserved" in urls["cams-api-history"]
