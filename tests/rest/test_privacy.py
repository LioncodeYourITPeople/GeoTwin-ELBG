"""Tests for GDPR privacy namespace endpoints."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))
sys.path.insert(0, str(ROOT / "rest"))

from auth.models import User
from app.dependencies.roles import RequireAuthenticated
from app.main import app


def _override_user(*roles: str):
    user = User(sub="privacy-test-user", username="privacy", name="Privacy User", roles=frozenset(roles))

    def dependency() -> User:
        return user

    return dependency


class TestPrivacyEndpoints:
    def test_export_requires_auth(self):
        client = TestClient(app)
        assert client.get("/api/privacy/me/export").status_code == 401

    def test_processing_info_requires_auth(self):
        client = TestClient(app)
        assert client.get("/api/privacy/me/processing-info").status_code == 401

    def test_erasure_request_requires_auth(self):
        client = TestClient(app)
        assert client.post("/api/privacy/me/erasure-request", json={}).status_code == 401

    def test_processing_info_returns_ropa_slice(self):
        app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
        try:
            client = TestClient(app)
            response = client.get("/api/privacy/me/processing-info")
            assert response.status_code == 200
            data = response.json()
            assert "processing_activities" in data
            assert "datasets" in data
            assert data["rights"]["export"] == "/api/privacy/me/export"
        finally:
            app.dependency_overrides.clear()

    def test_export_matches_me_export_shape(self):
        app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
        try:
            client = TestClient(app)
            response = client.get("/api/privacy/me/export")
            assert response.status_code == 200
            data = response.json()
            assert data["user_sub"] == "privacy-test-user"
            assert "proposals_created" in data
        finally:
            app.dependency_overrides.clear()

    def test_erasure_request_creates_ticket(self):
        app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
        try:
            client = TestClient(app)
            response = client.post(
                "/api/privacy/me/erasure-request",
                json={"reason": "test"},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "pending"
            assert data["request_id"]
        finally:
            app.dependency_overrides.clear()
