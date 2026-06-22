from fastapi.testclient import TestClient
import pytest

from auth.authorization import require_roles
from auth.exceptions import AuthorizationError
from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER
from auth.models import User
from app.dependencies.roles import RequireAdmin, RequireAuthenticated
from app.main import app


def _override_user(*roles: str):
    user = User(sub="test-user", username="tester", roles=frozenset(roles))

    def dependency() -> User:
        return user

    return dependency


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
    assert len(payload["sources"]) == 6
    assert payload["sources"][0]["source_id"]
    assert payload["ckan"] in {"ok", "unavailable", "not_configured"}
    assert payload["edc"] in {"ok", "unavailable", "not_configured"}


def test_me_requires_authentication():
    client = TestClient(app)
    response = client.get("/api/me")
    assert response.status_code == 401


def test_me_returns_profile_for_authenticated_user():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/me")
        assert response.status_code == 200
        payload = response.json()
        assert payload["username"] == "tester"
        assert payload["roles"] == ["researcher"]
    finally:
        app.dependency_overrides.clear()


def test_role_dependencies_enforce_platform_roles():
    outsider = User(sub="1", roles=frozenset({"offline_access"}))
    researcher = User(sub="2", roles=frozenset({ROLE_RESEARCHER}))
    operator = User(sub="3", roles=frozenset({ROLE_MUNICIPAL_EMPLOYEE}))
    admin = User(sub="4", roles=frozenset({ROLE_ADMIN}))

    authenticated = require_roles(ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER)
    operator_only = require_roles(ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE)
    admin_only = require_roles(ROLE_ADMIN)

    with pytest.raises(AuthorizationError):
        authenticated(outsider)

    assert authenticated(researcher) is researcher
    assert operator_only(operator) is operator

    with pytest.raises(AuthorizationError):
        operator_only(researcher)

    assert admin_only(admin) is admin

    with pytest.raises(AuthorizationError):
        admin_only(operator)


def test_pipelines_list_for_admin():
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    try:
        client = TestClient(app)
        response = client.get("/api/pipelines")
        assert response.status_code == 200
        payload = response.json()
        assert any(graph["name"] == "cams_demo" for graph in payload["graphs"])
    finally:
        app.dependency_overrides.clear()


def test_sources_list_for_researcher():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/sources")
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["sources"]) == 6
    finally:
        app.dependency_overrides.clear()


def test_platform_status_for_researcher():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/platform/status")
        assert response.status_code == 200
        payload = response.json()
        assert payload["ckan"] in {"ok", "unavailable", "not_configured"}
        assert payload["edc"] in {"ok", "unavailable", "not_configured"}
    finally:
        app.dependency_overrides.clear()
