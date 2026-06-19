"""Authentication helpers for external data source APIs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from sources.exceptions import SourceAuthError


@dataclass
class OAuth2Token:
    access_token: str
    expires_at: datetime
    token_type: str = "Bearer"

    @property
    def is_expired(self) -> bool:
        return datetime.now(UTC) >= self.expires_at

    def authorization_header(self) -> dict[str, str]:
        return {"Authorization": f"{self.token_type} {self.access_token}"}


async def fetch_oauth2_client_credentials(
    *,
    token_url: str,
    client_id: str,
    client_secret: str,
    scope: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> OAuth2Token:
    """Obtain an OAuth2 access token via the client-credentials grant."""
    data: dict[str, str] = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
    }
    if scope:
        data["scope"] = scope

    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        response = await http.post(
            token_url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    finally:
        if owns_client:
            await http.aclose()

    if response.status_code >= 400:
        raise SourceAuthError(
            f"OAuth2 token request failed ({response.status_code}): {response.text.strip()}",
        )

    payload = response.json()
    access_token = payload.get("access_token")
    if not access_token:
        raise SourceAuthError("OAuth2 token response did not include access_token")

    expires_in = int(payload.get("expires_in", 300))
    return OAuth2Token(
        access_token=access_token,
        expires_at=datetime.now(UTC) + timedelta(seconds=max(expires_in - 30, 0)),
        token_type=payload.get("token_type", "Bearer"),
    )


def build_private_token_header(api_key: str) -> dict[str, str]:
    """Header used by Copernicus CDS/ADS personal access tokens."""
    return {"PRIVATE-TOKEN": api_key}


def build_bearer_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def build_api_key_header(
    api_key: str,
    *,
    header_name: str = "Authorization",
    prefix: str = "",
) -> dict[str, str]:
    value = f"{prefix}{api_key}" if prefix else api_key
    return {header_name: value}


def extract_token_payload(payload: dict[str, Any]) -> OAuth2Token:
    access_token = payload.get("access_token")
    if not access_token:
        raise SourceAuthError("Token payload did not include access_token")
    expires_in = int(payload.get("expires_in", 300))
    return OAuth2Token(
        access_token=access_token,
        expires_at=datetime.now(UTC) + timedelta(seconds=max(expires_in - 30, 0)),
        token_type=payload.get("token_type", "Bearer"),
    )
