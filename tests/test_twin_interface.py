"""Twin Manager interface: GET /api/twin, auth login, and health contract."""

from __future__ import annotations

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.twin_auth import TwinAuthLoginError, TwinAuthTokens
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
    assert set(payload["capabilities"]) == set(TWIN_CAPABILITIES)
    assert {c for c in ("health", "platform", "sources", "pipelines", "ngsi-ld")} <= set(
        payload["capabilities"]
    )
    assert "sensitivity" in payload["capabilities"]
    assert "users" in payload["capabilities"]
    assert "alerts" not in payload["capabilities"]
    assert len(payload["pilots"]) >= 1
    assert payload["pilots"][0]["id"]
    assert payload["auth"]["type"] == "oidc"
    assert payload["auth"]["issuerUrls"]
    assert payload["auth"]["clientId"]
    assert payload["auth"]["loginPath"] == "/api/tm/auth/login"
    assert payload["auth"]["refreshPath"] == "/api/tm/auth/refresh"
    assert payload["entityTypes"]
    assert payload["links"]["health"] == "/health"
    assert payload["links"]["openapi"] == "/openapi.json"
    assert payload["links"]["tmBase"] == "/api/tm"
    assert all(len(p["bbox"]) == 4 for p in payload["pilots"])


def test_tm_auth_refresh_route_exists():
    client = TestClient(app)
    with patch(
        "app.routers.auth.refresh_with_token",
        side_effect=TwinAuthLoginError(
            "invalid_credentials",
            "Refresh token is invalid or expired.",
        ),
    ):
        response = client.post(
            "/api/tm/auth/refresh",
            json={"refresh_token": "bad"},
        )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_credentials"


def test_tm_auth_refresh_success():
    client = TestClient(app)
    tokens = TwinAuthTokens(
        access_token="tok2",
        token_type="bearer",
        expires_in=300,
        refresh_token="ref2",
        username="admin",
        roles=["admin"],
    )
    with patch("app.routers.auth.refresh_with_token", return_value=tokens):
        response = client.post(
            "/api/tm/auth/refresh",
            json={"refresh_token": "ref"},
        )
    assert response.status_code == 200
    payload = response.json()
    assert payload["access_token"] == "tok2"
    assert payload["refresh_token"] == "ref2"
    assert payload["user"]["username"] == "admin"


def test_tm_auth_login_route_exists():
    client = TestClient(app)
    with patch(
        "app.routers.auth.login_with_password",
        side_effect=TwinAuthLoginError(
            "user_not_found",
            "User has not been created on this twin.",
            detail="missing-user",
        ),
    ):
        response = client.post(
            "/api/tm/auth/login",
            json={"username": "missing-user", "password": "x"},
        )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "user_not_found"


def test_tm_required_capability_routes_exist():
    """Management routes must exist (auth may fail; 404/405 means missing)."""
    client = TestClient(app)
    for path in (
        "/api/tm/platform/status",
        "/api/tm/sources",
        "/api/tm/pipelines",
        "/api/tm/ngsi-ld/entities",
        "/api/tm/catalog/datasets",
        "/api/tm/map/layers",
        "/api/tm/layers",
        "/api/tm/files/_probe",
        "/api/tm/ml/jobs",
        "/api/tm/scenarios/readiness",
        "/api/tm/proposals",
        "/api/tm/sharing/requests",
        "/api/tm/me",
        "/api/tm/map/stations",
        "/api/tm/map/basemap",
        "/api/tm/compliance/ai-notice",
        "/api/tm/platform/options",
        "/api/tm/sensitivity/runs",
        "/api/tm/admin/users",
    ):
        response = client.get(path)
        assert response.status_code not in {404, 405}, f"{path} -> {response.status_code}"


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


def test_auth_login_user_not_found():
    client = TestClient(app)
    with patch(
        "app.routers.auth.login_with_password",
        side_effect=TwinAuthLoginError(
            "user_not_found",
            "User has not been created on this twin.",
            detail="missing-user",
        ),
    ):
        response = client.post(
            "/api/auth/login",
            json={"username": "missing-user", "password": "x"},
        )
    assert response.status_code == 401
    detail = response.json()["detail"]
    assert detail["code"] == "user_not_found"


def test_auth_login_invalid_credentials():
    client = TestClient(app)
    with patch(
        "app.routers.auth.login_with_password",
        side_effect=TwinAuthLoginError(
            "invalid_credentials",
            "Invalid username or password.",
        ),
    ):
        response = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "wrong"},
        )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_credentials"


def test_auth_login_unavailable():
    client = TestClient(app)
    with patch(
        "app.routers.auth.login_with_password",
        side_effect=TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service is unavailable.",
        ),
    ):
        response = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "admin1234"},
        )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "auth_unavailable"


def test_auth_login_success():
    client = TestClient(app)
    tokens = TwinAuthTokens(
        access_token="tok",
        token_type="bearer",
        expires_in=300,
        refresh_token="ref",
        username="admin",
        roles=["admin"],
    )
    with patch("app.routers.auth.login_with_password", return_value=tokens):
        response = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "admin1234"},
        )
    assert response.status_code == 200
    payload = response.json()
    assert payload["access_token"] == "tok"
    assert payload["token_type"] == "bearer"
    assert payload["expires_in"] == 300
    assert payload["refresh_token"] == "ref"
    assert payload["user"] == {"username": "admin", "roles": ["admin"], "exists": True}
