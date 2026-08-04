"""Unit tests for Twin Manager password login service."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.services.twin_auth import TwinAuthLoginError, login_with_password


def test_login_user_not_found_across_realms():
    settings = MagicMock()
    settings.realms = ("nestos", "sandanski")
    settings.keycloak_url = "http://keycloak"
    settings.keycloak_dashboard_client_id = "geotwin-dashboard"
    settings.keycloak_verify_ssl = True

    with (
        patch("app.services.twin_auth.get_auth_settings", return_value=settings),
        patch("app.services.twin_auth.fetch_admin_token", return_value="admin-tok"),
        patch("app.services.twin_auth.lookup_user_by_username", return_value=None),
    ):
        with pytest.raises(TwinAuthLoginError) as exc_info:
            login_with_password("missing", "x")
    assert exc_info.value.code == "user_not_found"


def test_login_invalid_credentials_when_user_exists():
    settings = MagicMock()
    settings.realms = ("nestos",)
    settings.keycloak_url = "http://keycloak"
    settings.keycloak_dashboard_client_id = "geotwin-dashboard"
    settings.keycloak_verify_ssl = True

    mock_response = MagicMock()
    mock_response.status_code = 401
    mock_response.json.return_value = {"error": "invalid_grant"}
    mock_response.text = "invalid"

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.post.return_value = mock_response

    with (
        patch("app.services.twin_auth.get_auth_settings", return_value=settings),
        patch("app.services.twin_auth.fetch_admin_token", return_value="admin-tok"),
        patch(
            "app.services.twin_auth.lookup_user_by_username",
            return_value={"username": "admin"},
        ),
        patch("app.services.twin_auth.httpx.Client", return_value=mock_client),
    ):
        with pytest.raises(TwinAuthLoginError) as exc_info:
            login_with_password("admin", "wrong")
    assert exc_info.value.code == "invalid_credentials"


def test_login_success_returns_roles_from_jwt():
    settings = MagicMock()
    settings.realms = ("nestos",)
    settings.keycloak_url = "http://keycloak"
    settings.keycloak_dashboard_client_id = "geotwin-dashboard"
    settings.keycloak_verify_ssl = True

    # Header.payload.sig — payload is {"preferred_username":"admin","realm_access":{"roles":["admin","offline_access"]}}
    import base64
    import json

    def b64(obj: dict) -> str:
        raw = json.dumps(obj, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    access = ".".join(
        [
            b64({"alg": "none"}),
            b64(
                {
                    "preferred_username": "admin",
                    "realm_access": {"roles": ["admin", "offline_access", "default-roles-nestos"]},
                }
            ),
            "sig",
        ]
    )

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "access_token": access,
        "token_type": "Bearer",
        "expires_in": 300,
        "refresh_token": "refresh",
    }

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.post.return_value = mock_response

    with (
        patch("app.services.twin_auth.get_auth_settings", return_value=settings),
        patch("app.services.twin_auth.fetch_admin_token", return_value="admin-tok"),
        patch(
            "app.services.twin_auth.lookup_user_by_username",
            return_value={"username": "admin"},
        ),
        patch("app.services.twin_auth.httpx.Client", return_value=mock_client),
    ):
        tokens = login_with_password("admin", "admin1234")

    assert tokens.access_token == access
    assert tokens.username == "admin"
    assert tokens.roles == ["admin"]
    assert tokens.refresh_token == "refresh"
    assert tokens.expires_in == 300
