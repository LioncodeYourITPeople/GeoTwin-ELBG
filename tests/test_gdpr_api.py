"""Tests for GDPR data subject rights API endpoints."""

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
    user = User(sub="gdpr-test-user", username="gdpr_tester", name="GDPR Tester", roles=frozenset(roles))

    def dependency() -> User:
        return user

    return dependency


class TestGdprEndpoints:
    def test_me_data_requires_auth(self):
        client = TestClient(app)
        response = client.get("/api/me/data")
        assert response.status_code == 401

    def test_me_export_requires_auth(self):
        client = TestClient(app)
        response = client.get("/api/me/export")
        assert response.status_code == 401

    def test_me_delete_requires_auth(self):
        client = TestClient(app)
        response = client.delete("/api/me")
        assert response.status_code == 401

    def test_me_data_returns_export_structure(self):
        app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
        try:
            client = TestClient(app)
            response = client.get("/api/me/data")
            assert response.status_code == 200
            data = response.json()
            assert "user_sub" in data
            assert "exported_at" in data
            assert "proposals_created" in data
            assert "proposals_decided" in data
            assert "comments" in data
            assert "audit_events" in data
            assert "data_share_requests" in data
            assert "data_share_grants" in data
        finally:
            app.dependency_overrides.clear()

    def test_me_export_returns_json(self):
        app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
        try:
            client = TestClient(app)
            response = client.get("/api/me/export")
            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, dict)
            assert data["user_sub"] == "gdpr-test-user"
        finally:
            app.dependency_overrides.clear()

    def test_me_delete_returns_anonymization_summary(self):
        app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
        try:
            client = TestClient(app)
            response = client.delete("/api/me")
            assert response.status_code == 200
            data = response.json()
            assert "message" in data
            assert "anonymized_pseudonym" in data
            assert "affected_records" in data
            assert data["anonymized_pseudonym"].startswith("deleted_user_")
        finally:
            app.dependency_overrides.clear()

    def test_me_data_structure_has_all_fields(self):
        app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
        try:
            client = TestClient(app)
            response = client.get("/api/me/data")
            data = response.json()
            assert isinstance(data["proposals_created"], list)
            assert isinstance(data["proposals_decided"], list)
            assert isinstance(data["proposals_assigned"], list)
            assert isinstance(data["comments"], list)
            assert isinstance(data["audit_events"], list)
            assert isinstance(data["data_share_requests"], list)
            assert isinstance(data["data_share_grants"], list)
            assert isinstance(data["data_share_audit_events"], list)
        finally:
            app.dependency_overrides.clear()
