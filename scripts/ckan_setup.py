#!/usr/bin/env python3
"""Bootstrap CKAN organization and API token for GeoTwin catalog sync."""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"


def load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            values[key.strip()] = value.strip()
    for key, value in os.environ.items():
        values[key] = value
    return values


def wait_for_ckan(base_url: str, timeout: float = 180.0) -> None:
    deadline = time.time() + timeout
    url = f"{base_url.rstrip('/')}/api/3/action/status_show"
    while time.time() < deadline:
        try:
            response = httpx.get(url, timeout=5.0)
            if response.status_code == 200:
                print(f"[ckan_setup] CKAN is ready at {base_url}")
                return
        except httpx.HTTPError:
            pass
        time.sleep(3)
    raise RuntimeError(f"CKAN did not become ready at {base_url}")


def ckan_action(
    base_url: str,
    action: str,
    *,
    api_key: str | None = None,
    payload: dict | None = None,
) -> dict:
    headers: dict[str, str] = {}
    if api_key:
        headers["Authorization"] = api_key
    response = httpx.post(
        f"{base_url.rstrip('/')}/api/3/action/{action}",
        json=payload or {},
        headers=headers,
        timeout=30.0,
    )
    response.raise_for_status()
    body = response.json()
    if not body.get("success"):
        raise RuntimeError(f"CKAN action {action} failed: {body.get('error')}")
    return body["result"]


def ensure_organization(base_url: str, api_key: str, org_name: str) -> None:
    try:
        ckan_action(base_url, "organization_show", api_key=api_key, payload={"id": org_name})
        print(f"[ckan_setup] Organization '{org_name}' already exists")
    except Exception:
        ckan_action(
            base_url,
            "organization_create",
            api_key=api_key,
            payload={
                "name": org_name,
                "title": "GeoTwin-ELBG",
                "description": "Cross-border environmental digital twin pilot (Nestos GR / Sandanski BG).",
            },
        )
        print(f"[ckan_setup] Created organization '{org_name}'")


def create_api_token(base_url: str, api_key: str, admin_user: str) -> str:
    result = ckan_action(
        base_url,
        "api_token_create",
        api_key=api_key,
        payload={
            "user": admin_user,
            "name": "geotwin-catalog-sync",
        },
    )
    token = result["token"]
    print("[ckan_setup] Created catalog sync API token")
    return token


def login_sysadmin(base_url: str, username: str, password: str) -> str:
    response = httpx.post(
        f"{base_url.rstrip('/')}/api/3/action/login",
        json={"id": username, "password": password},
        timeout=30.0,
    )
    response.raise_for_status()
    body = response.json()
    if not body.get("success"):
        raise RuntimeError(f"CKAN login failed: {body.get('error')}")
    return body["result"]["user"]["apikey"]


def update_env_file(key: str, value: str) -> None:
    if not ENV_FILE.is_file():
        ENV_FILE.write_text(f"{key}={value}\n", encoding="utf-8")
        return

    content = ENV_FILE.read_text(encoding="utf-8")
    pattern = re.compile(rf"^{re.escape(key)}=.*$", re.MULTILINE)
    line = f"{key}={value}"
    if pattern.search(content):
        content = pattern.sub(line, content)
    else:
        if content and not content.endswith("\n"):
            content += "\n"
        content += f"{line}\n"
    ENV_FILE.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap GeoTwin CKAN catalog")
    parser.add_argument("--write-env", action="store_true", help="Write CKAN_API_KEY to .env")
    args = parser.parse_args()

    env = load_env()
    base_url = env.get("CKAN_BASE_URL", "http://localhost:5000")
    org_name = env.get("CKAN_ORG", "geotwin")
    admin_user = env.get("CKAN_SYSADMIN_NAME", "ckan_admin")
    admin_password = env.get("CKAN_SYSADMIN_PASSWORD", "ckan_admin")

    wait_for_ckan(base_url)

    existing_key = env.get("CKAN_API_KEY", "").strip()
    if existing_key:
        api_key = existing_key
        print("[ckan_setup] Using existing CKAN_API_KEY from environment")
    else:
        api_key = login_sysadmin(base_url, admin_user, admin_password)

    ensure_organization(base_url, api_key, org_name)

    if not existing_key:
        token = create_api_token(base_url, api_key, admin_user)
        if args.write_env:
            update_env_file("CKAN_BASE_URL", base_url)
            update_env_file("CKAN_API_KEY", token)
            print(f"[ckan_setup] Wrote CKAN_BASE_URL and CKAN_API_KEY to {ENV_FILE}")

    print("[ckan_setup] Done.")
    print(f"  CKAN UI : {base_url}")
    print(f"  Org     : {org_name}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[ckan_setup] {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
