#!/usr/bin/env python3
"""Interactive CDSE openEO device-code login → refresh token for .env.

CDSE openEO often rejects Sentinel Hub client-credentials tokens (TokenInvalid)
even when the token endpoint returns 200. The supported interactive path uses
the backend's public OIDC client (device code + PKCE) and stores a refresh token.

Usage:
  make auth.openeo-login
  # or: .venv/bin/python scripts/auth/openeo_device_login.py
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import secrets
import sys
import time
from typing import Any
from urllib.parse import urljoin

import httpx

from sources.config import get_openeo_settings
from sources.health import clear_settings_cache


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _discover_oidc(base_url: str, provider_id: str) -> dict[str, Any]:
    with httpx.Client(timeout=30.0) as client:
        oidc = client.get(urljoin(base_url.rstrip("/") + "/", "credentials/oidc")).raise_for_status().json()
        providers = oidc.get("providers") or []
        provider = next((p for p in providers if p.get("id") == provider_id), None)
        if provider is None and providers:
            provider = providers[0]
        if not isinstance(provider, dict):
            raise RuntimeError(f"No OIDC provider found at {base_url}/credentials/oidc")

        default_clients = provider.get("default_clients") or []
        client_info = next(
            (
                c
                for c in default_clients
                if any("device_code" in str(g) for g in (c.get("grant_types") or []))
            ),
            None,
        )
        if not isinstance(client_info, dict) or not client_info.get("id"):
            raise RuntimeError("No default OIDC client supporting device_code was advertised")

        issuer = str(provider.get("issuer") or "").rstrip("/")
        well_known = client.get(f"{issuer}/.well-known/openid-configuration").raise_for_status().json()
        return {
            "provider_id": str(provider.get("id") or provider_id),
            "client_id": str(client_info["id"]),
            "scopes": " ".join(provider.get("scopes") or ["openid", "email"]),
            "device_authorization_endpoint": well_known["device_authorization_endpoint"],
            "token_endpoint": well_known["token_endpoint"],
        }


def _device_login(discovery: dict[str, Any]) -> dict[str, Any]:
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    client_id = discovery["client_id"]

    with httpx.Client(timeout=30.0) as client:
        device = client.post(
            discovery["device_authorization_endpoint"],
            data={
                "client_id": client_id,
                "scope": discovery["scopes"],
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if device.status_code >= 400:
            raise RuntimeError(f"Device authorization failed ({device.status_code}): {device.text}")
        payload = device.json()
        verification_uri = payload.get("verification_uri_complete") or payload.get("verification_uri")
        user_code = payload.get("user_code")
        device_code = payload["device_code"]
        interval = int(payload.get("interval") or 5)
        expires_in = int(payload.get("expires_in") or 300)

        print("\nComplete CDSE login in a browser:")
        print(f"  {verification_uri}")
        if user_code and "user_code=" not in str(verification_uri):
            print(f"  user code: {user_code}")
        print("Waiting for authorization...\n")

        deadline = time.time() + expires_in
        while time.time() < deadline:
            time.sleep(interval)
            token = client.post(
                discovery["token_endpoint"],
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    "device_code": device_code,
                    "client_id": client_id,
                    "code_verifier": verifier,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            if token.status_code < 400:
                return token.json()
            err = token.json() if token.headers.get("content-type", "").startswith("application/json") else {}
            error = err.get("error") if isinstance(err, dict) else None
            if error in {"authorization_pending", "slow_down"}:
                if error == "slow_down":
                    interval += 5
                continue
            raise RuntimeError(f"Token poll failed ({token.status_code}): {token.text}")

    raise RuntimeError("Device login timed out before authorization completed")


def _verify_openeo(base_url: str, provider_id: str, access_token: str) -> None:
    headers = {"Authorization": f"Bearer oidc/{provider_id}/{access_token}"}
    with httpx.Client(timeout=30.0) as client:
        me = client.get(urljoin(base_url.rstrip("/") + "/", "me"), headers=headers)
        if me.status_code >= 400:
            raise RuntimeError(f"openEO /me failed ({me.status_code}): {me.text[:300]}")
        body = me.json() if me.headers.get("content-type", "").startswith("application/json") else {}
        user_id = body.get("user_id") if isinstance(body, dict) else None
        print(f"openEO /me OK (user_id={user_id})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CDSE openEO device-code login for GeoTwin-ELBG")
    parser.add_argument(
        "--base-url",
        default=None,
        help="openEO base URL (default: OPENEO_BASE_URL or non-federated CDSE)",
    )
    parser.add_argument(
        "--provider-id",
        default=None,
        help="OIDC provider id (default: OPENEO_OIDC_PROVIDER_ID or CDSE)",
    )
    args = parser.parse_args(argv)

    clear_settings_cache()
    cfg = get_openeo_settings()
    base_url = (args.base_url or cfg.base_url or "").strip()
    if "openeofed" in base_url:
        print(
            "Note: OPENEO_BASE_URL points at openeofed; preferring "
            "https://openeo.dataspace.copernicus.eu/openeo/1.0",
            file=sys.stderr,
        )
        base_url = "https://openeo.dataspace.copernicus.eu/openeo/1.0"
    if not base_url:
        base_url = "https://openeo.dataspace.copernicus.eu/openeo/1.0"
    provider_id = (args.provider_id or cfg.oidc_provider_id or "CDSE").strip()

    discovery = _discover_oidc(base_url, provider_id)
    tokens = _device_login(discovery)
    access = tokens.get("access_token")
    refresh = tokens.get("refresh_token")
    if not access:
        raise RuntimeError("Token response missing access_token")
    _verify_openeo(base_url, discovery["provider_id"], access)

    print("\nAdd these to .env (keep your existing CDSE_CLIENT_* for STAC if needed):\n")
    print(f"OPENEO_BASE_URL={base_url}")
    print(f"OPENEO_OIDC_PROVIDER_ID={discovery['provider_id']}")
    print(f"OPENEO_OIDC_CLIENT_ID={discovery['client_id']}")
    if refresh:
        print(f"CDSE_REFRESH_TOKEN={refresh}")
    else:
        print(
            "# WARNING: no refresh_token returned; re-run login when the access token expires",
            file=sys.stderr,
        )
    print("\nThen re-run: make pipelines.sentinel-openeo")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
