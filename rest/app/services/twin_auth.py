"""Password login against Keycloak for Twin Manager (POST /api/auth/login)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx
import jwt

from auth.config import AuthSettings, get_auth_settings
from auth.keycloak_admin import fetch_admin_token, lookup_user_by_username

logger = logging.getLogger("geotwin.twin_auth")

_IGNORED_REALM_ROLES = frozenset({"offline_access", "uma_authorization"})


class TwinAuthLoginError(Exception):
    """Structured failure for Twin Manager login (maps to FastAPI detail)."""

    def __init__(self, code: str, message: str, *, detail: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail


@dataclass(frozen=True, slots=True)
class TwinAuthTokens:
    access_token: str
    token_type: str
    expires_in: int
    refresh_token: str | None
    username: str
    roles: list[str]


def _auth_detail(code: str, message: str, detail: str | None = None) -> dict[str, str]:
    body: dict[str, str] = {"code": code, "message": message}
    if detail is not None:
        body["detail"] = detail
    return body


def login_error_detail(exc: TwinAuthLoginError) -> dict[str, str]:
    return _auth_detail(exc.code, exc.message, exc.detail)


def _roles_from_access_token(access_token: str) -> list[str]:
    try:
        payload = jwt.decode(
            access_token,
            options={
                "verify_signature": False,
                "verify_exp": False,
                "verify_aud": False,
                "verify_iss": False,
            },
        )
    except jwt.InvalidTokenError:
        return []

    realm_access = payload.get("realm_access") if isinstance(payload, dict) else None
    raw = realm_access.get("roles") if isinstance(realm_access, dict) else None
    if not isinstance(raw, list):
        return []

    roles: list[str] = []
    for role in raw:
        if not isinstance(role, str):
            continue
        if role in _IGNORED_REALM_ROLES or role.startswith("default-roles-"):
            continue
        roles.append(role)
    return roles


def _username_from_token(access_token: str, fallback: str) -> str:
    try:
        payload = jwt.decode(
            access_token,
            options={
                "verify_signature": False,
                "verify_exp": False,
                "verify_aud": False,
                "verify_iss": False,
            },
        )
    except jwt.InvalidTokenError:
        return fallback
    preferred = payload.get("preferred_username") if isinstance(payload, dict) else None
    if isinstance(preferred, str) and preferred.strip():
        return preferred.strip()
    return fallback


def _find_realms_for_username(
    settings: AuthSettings,
    username: str,
) -> list[str]:
    try:
        admin_token = fetch_admin_token()
    except Exception as exc:
        logger.warning("Keycloak admin token unavailable: %s", exc)
        raise TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service is unavailable.",
            detail=str(exc),
        ) from exc

    matching: list[str] = []
    for realm in settings.realms:
        try:
            user = lookup_user_by_username(admin_token, realm, username)
        except RuntimeError as exc:
            logger.warning("Keycloak Admin user lookup failed for realm %s: %s", realm, exc)
            raise TwinAuthLoginError(
                "auth_unavailable",
                "Authentication service is unavailable.",
                detail=str(exc),
            ) from exc
        if user is not None:
            matching.append(realm)
    return matching


def _password_grant(
    settings: AuthSettings,
    *,
    realm: str,
    username: str,
    password: str,
) -> dict[str, Any] | None:
    """Return token payload on success, None on invalid credentials.

    Raises TwinAuthLoginError(auth_unavailable) when Keycloak cannot be reached
    or returns an unexpected error.
    """
    token_url = (
        f"{settings.keycloak_url.rstrip('/')}/realms/{realm}"
        "/protocol/openid-connect/token"
    )
    data = {
        "grant_type": "password",
        "client_id": settings.keycloak_dashboard_client_id,
        "username": username,
        "password": password,
        "scope": "openid profile email",
    }

    try:
        with httpx.Client(timeout=15.0, verify=settings.keycloak_verify_ssl) as client:
            response = client.post(
                token_url,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
    except httpx.HTTPError as exc:
        logger.warning("Keycloak token endpoint unreachable (%s): %s", realm, exc)
        raise TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service is unavailable.",
            detail=str(exc),
        ) from exc

    if response.status_code == 200:
        payload = response.json()
        if isinstance(payload, dict) and isinstance(payload.get("access_token"), str):
            return payload
        raise TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service returned an invalid token response.",
        )

    # Keycloak uses 401 for bad password; sometimes 400 with invalid_grant.
    if response.status_code in (400, 401):
        try:
            err = response.json()
        except ValueError:
            err = {}
        error = err.get("error") if isinstance(err, dict) else None
        if error == "invalid_grant" or (
            response.status_code == 401 and error not in {"unauthorized_client", "invalid_client"}
        ):
            return None
        raise TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service returned an error.",
            detail=response.text[:500],
        )

    if response.status_code >= 500:
        raise TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service is unavailable.",
            detail=response.text[:500],
        )

    raise TwinAuthLoginError(
        "auth_unavailable",
        "Authentication service returned an unexpected status.",
        detail=f"HTTP {response.status_code}: {response.text[:300]}",
    )


def login_with_password(username: str, password: str) -> TwinAuthTokens:
    """Authenticate username/password for Twin Manager.

    Distinguishes user_not_found (Admin API) from invalid_credentials (password grant).
    """
    settings = get_auth_settings()
    cleaned = username.strip()
    if not cleaned or not password:
        raise TwinAuthLoginError(
            "invalid_credentials",
            "Username and password are required.",
        )

    matching_realms = _find_realms_for_username(settings, cleaned)
    if not matching_realms:
        raise TwinAuthLoginError(
            "user_not_found",
            "User has not been created on this twin.",
            detail=cleaned,
        )

    saw_invalid = False
    for realm in matching_realms:
        tokens = _password_grant(
            settings,
            realm=realm,
            username=cleaned,
            password=password,
        )
        if tokens is None:
            saw_invalid = True
            continue

        access_token = str(tokens["access_token"])
        expires_in = tokens.get("expires_in")
        if not isinstance(expires_in, int):
            expires_in = 300
        refresh = tokens.get("refresh_token")
        refresh_token = refresh if isinstance(refresh, str) else None
        token_type = tokens.get("token_type")
        if not isinstance(token_type, str) or not token_type.strip():
            token_type = "bearer"

        return TwinAuthTokens(
            access_token=access_token,
            token_type=token_type.lower(),
            expires_in=expires_in,
            refresh_token=refresh_token,
            username=_username_from_token(access_token, cleaned),
            roles=_roles_from_access_token(access_token),
        )

    if saw_invalid:
        raise TwinAuthLoginError(
            "invalid_credentials",
            "Invalid username or password.",
        )

    raise TwinAuthLoginError(
        "auth_unavailable",
        "Authentication service is unavailable.",
    )


def _tokens_from_keycloak_payload(
    payload: dict[str, Any],
    *,
    username_fallback: str = "",
) -> TwinAuthTokens:
    access_token = str(payload["access_token"])
    expires_in = payload.get("expires_in")
    if not isinstance(expires_in, int):
        expires_in = 300
    refresh = payload.get("refresh_token")
    refresh_token = refresh if isinstance(refresh, str) else None
    token_type = payload.get("token_type")
    if not isinstance(token_type, str) or not token_type.strip():
        token_type = "bearer"
    return TwinAuthTokens(
        access_token=access_token,
        token_type=token_type.lower(),
        expires_in=expires_in,
        refresh_token=refresh_token,
        username=_username_from_token(access_token, username_fallback or "user"),
        roles=_roles_from_access_token(access_token),
    )


def _refresh_grant(
    settings: AuthSettings,
    *,
    realm: str,
    refresh_token: str,
) -> dict[str, Any] | None:
    """Return token payload on success, None on invalid/expired refresh."""
    token_url = (
        f"{settings.keycloak_url.rstrip('/')}/realms/{realm}"
        "/protocol/openid-connect/token"
    )
    data = {
        "grant_type": "refresh_token",
        "client_id": settings.keycloak_dashboard_client_id,
        "refresh_token": refresh_token,
    }
    try:
        with httpx.Client(timeout=15.0, verify=settings.keycloak_verify_ssl) as client:
            response = client.post(
                token_url,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
    except httpx.HTTPError as exc:
        logger.warning("Keycloak refresh endpoint unreachable (%s): %s", realm, exc)
        raise TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service is unavailable.",
            detail=str(exc),
        ) from exc

    if response.status_code == 200:
        payload = response.json()
        if isinstance(payload, dict) and isinstance(payload.get("access_token"), str):
            return payload
        raise TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service returned an invalid token response.",
        )

    if response.status_code in (400, 401):
        return None

    if response.status_code >= 500:
        raise TwinAuthLoginError(
            "auth_unavailable",
            "Authentication service is unavailable.",
            detail=response.text[:500],
        )

    raise TwinAuthLoginError(
        "auth_unavailable",
        "Authentication service returned an unexpected status.",
        detail=f"HTTP {response.status_code}: {response.text[:300]}",
    )


def refresh_with_token(refresh_token: str) -> TwinAuthTokens:
    """Exchange a refresh token for a new access token (Twin Manager)."""
    settings = get_auth_settings()
    cleaned = refresh_token.strip()
    if not cleaned:
        raise TwinAuthLoginError(
            "invalid_credentials",
            "Refresh token is required.",
        )

    for realm in settings.realms:
        payload = _refresh_grant(settings, realm=realm, refresh_token=cleaned)
        if payload is None:
            continue
        return _tokens_from_keycloak_payload(payload)

    raise TwinAuthLoginError(
        "invalid_credentials",
        "Refresh token is invalid or expired.",
    )
