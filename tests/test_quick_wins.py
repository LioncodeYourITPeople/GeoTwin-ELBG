"""Tests for catalog model card enrichment and KPI evidence API."""

from __future__ import annotations

from catalog.model_cards import enrich_model_card
from fastapi.testclient import TestClient

from app.dependencies.roles import RequireAdmin
from app.main import app
from auth.keycloak_roles import ROLE_ADMIN
from auth.models import User


def test_enrich_model_card_preserves_static_fields():
    base = {
        "model_name": "lstm-forecast",
        "shap_available": False,
        "metrics": {"note": "See registry"},
    }
    enriched = enrich_model_card("geotwin-model-card-lstm", base)
    assert enriched is not None
    assert enriched["model_name"] == "lstm-forecast"
    assert enriched["shap_available"] is False


def test_catalog_model_card_dataset_exposes_model_card():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets/geotwin-model-card-lstm")
    assert response.status_code == 200
    payload = response.json()
    assert payload["ai_generated"] is True
    assert payload["model_card"]["model_name"] == "lstm-forecast"
    assert payload["model_card"]["shap_available"] is False


def test_catalog_non_model_dataset_has_no_model_card():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets/geotwin-osm-roads")
    assert response.status_code == 200
    payload = response.json()
    assert payload["ai_generated"] is False
    assert payload["model_card"] is None


def _override_admin() -> User:
    return User(sub="admin-user", username="admin", roles=frozenset({ROLE_ADMIN}))


def test_kpi_evidence_requires_admin():
    client = TestClient(app)
    response = client.get("/api/platform/kpi-evidence")
    assert response.status_code == 401


def test_kpi_evidence_for_admin():
    app.dependency_overrides[RequireAdmin] = _override_admin
    try:
        client = TestClient(app)
        response = client.get("/api/platform/kpi-evidence")
        assert response.status_code == 200
        payload = response.json()
        assert "generated_at" in payload
        assert "kpis" in payload
        assert "repository_assets" in payload
        kpi_ids = {item["id"] for item in payload["kpis"]}
        assert "forecasts_per_month" in kpi_ids
        assert "alerts_per_quarter" in kpi_ids
        assert "whatif_runs_total" in kpi_ids
        assets = payload["repository_assets"]
        assert assets["open_datasets"] >= 9
        assert assets["pipeline_graphs"] >= 1
    finally:
        app.dependency_overrides.clear()
