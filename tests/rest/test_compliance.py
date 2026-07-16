"""Tests for EU AI Act compliance API."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))
sys.path.insert(0, str(ROOT / "rest"))

from app.main import app


def test_ai_notice_public():
    client = TestClient(app)
    response = client.get("/api/compliance/ai-notice")
    assert response.status_code == 200
    data = response.json()
    assert data["risk_classification"] == "limited_risk"
    assert data["shap_available"] is False
    assert data["help_manual_path"] == "/help/ai-transparency"
    assert data["disclaimer_en"]
    assert data["disclaimer_el"]
