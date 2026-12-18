#!/usr/bin/env python3
"""Import GeoTwin NGSI-LD schema presets into the EU LDT Data Modeller (Nestos API)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRESETS = ROOT / "data-modeller" / "presets" / "geotwin-schemas.json"

DEFAULT_API = "http://127.0.0.1:3010"
DM_BACKEND_CONTAINER = "geotwin-dm-backend"
REFERENCE_NAMES = (
    "geotwin_air_quality_observed",
    "geotwin_weather_observed",
    "geotwin_point_of_interest",
)


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default).strip()


def wait_for_health(base_url: str, timeout_sec: float = 120.0) -> None:
    deadline = time.time() + timeout_sec
    health = f"{base_url.rstrip('/')}/api/v1/health/live"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(health, timeout=3) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(2)
    raise SystemExit(f"Data Modeller API not healthy at {health}")


def ensure_keycloak_proxy(realm: str) -> None:
    """JWT verify inside dm-backend reaches Keycloak at http://localhost:8080 via socat."""
    well_known = f"http://127.0.0.1:8080/realms/{realm}/.well-known/openid-configuration"
    result = subprocess.run(
        [
            "docker",
            "exec",
            DM_BACKEND_CONTAINER,
            "curl",
            "-fsS",
            "-m",
            "3",
            well_known,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return
    raise SystemExit(
        "Data Modeller API cannot reach Keycloak (socat sidecar not attached). Run:\n"
        "  make data-modeller.up\n"
        "or:\n"
        "  docker compose -f docker-compose.data-modeller.yml up -d --force-recreate "
        "dm-keycloak-proxy dm-keycloak-proxy-sandanski"
    )


def fetch_token() -> str:
    keycloak = _env("KEYCLOAK_URL", "http://localhost:8080").rstrip("/")
    realm = _env("DM_SEED_REALM", "nestos")
    client_id = _env("DM_OIDC_CLIENT_ID", "tool9")
    username = _env("DM_SEED_USERNAME", "demo")
    password = _env("DM_SEED_PASSWORD", "demo1234")
    token_url = f"{keycloak}/realms/{realm}/protocol/openid-connect/token"
    # tool9 password grant must request openid or Keycloak userinfo returns 403 and the
    # Data Modeller API treats the token as inactive (login loop / seed 401).
    body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "client_id": client_id,
            "username": username,
            "password": password,
            "scope": "openid profile email",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        token_url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"Keycloak token request failed ({exc.code}): {detail}") from exc
    token = payload.get("access_token")
    if not token:
        raise SystemExit("Keycloak did not return access_token")
    return token


def _request(
    method: str,
    url: str,
    token: str,
    *,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, bytes]:
    hdrs = {"Authorization": f"Bearer {token}"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def _schema_list_items(payload: object) -> list[dict]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("content", "data", "items"):
            block = payload.get(key)
            if isinstance(block, list):
                return [item for item in block if isinstance(item, dict)]
    return []


def _list_schema_items(base_url: str, token: str) -> list[dict]:
    url = f"{base_url.rstrip('/')}/api/v1/schemas?limit=200"
    status, body = _request("GET", url, token)
    if status != 200:
        raise SystemExit(
            "Cannot list existing schemas "
            f"({status}): {body.decode('utf-8', errors='replace')}"
        )
    payload = json.loads(body.decode("utf-8"))
    return _schema_list_items(payload)


def existing_reference_names(base_url: str, token: str) -> set[str]:
    names: set[str] = set()
    for item in _list_schema_items(base_url, token):
        ref = item.get("referenceName")
        if ref:
            names.add(str(ref))
    return names


def schemas_by_reference_name(base_url: str, token: str) -> dict[str, list[dict]]:
    """All list rows per referenceName (re-imports / uploads create duplicates)."""
    by_ref: dict[str, list[dict]] = {}
    for item in _list_schema_items(base_url, token):
        ref = item.get("referenceName")
        if ref:
            by_ref.setdefault(str(ref), []).append(item)
    return by_ref


def _normalize_json(value: object) -> str:
    if isinstance(value, str):
        value = json.loads(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def refresh_preset_synth_json(
    base_url: str, token: str, schema_id: str, synth_json: object, *, label: str
) -> None:
    url = f"{base_url.rstrip('/')}/api/v1/schemas/{schema_id}"
    body = json.dumps({"JSON": synth_json, "validate": False}).encode("utf-8")
    status, resp_body = _request(
        "PUT",
        url,
        token,
        data=body,
        headers={"Content-Type": "application/json"},
    )
    if status != 200:
        raise SystemExit(
            f"Failed to refresh synth JSON for {label} ({status}): "
            f"{resp_body.decode('utf-8', errors='replace')}"
        )
    print(f"Refreshed synth JSON for {label} ({schema_id}).")


def import_presets(base_url: str, token: str, presets: list[dict]) -> None:
    boundary = "geotwin-dm-boundary-7f3a"
    file_body = json.dumps(presets).encode("utf-8")
    parts = [
        f"--{boundary}\r\n".encode(),
        b'Content-Disposition: form-data; name="file"; filename="geotwin-schemas.json"\r\n',
        b"Content-Type: application/json\r\n\r\n",
        file_body,
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    body = b"".join(parts)
    url = f"{base_url.rstrip('/')}/api/v1/schemas/import/presets"
    status, resp_body = _request(
        "POST",
        url,
        token,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    if status not in (200, 201):
        raise SystemExit(
            f"Import failed ({status}): {resp_body.decode('utf-8', errors='replace')}"
        )
    print(resp_body.decode("utf-8"))


def main() -> int:
    base_url = _env("DM_API_URL", DEFAULT_API)
    realm = _env("DM_SEED_REALM", "nestos")
    wait_for_health(base_url)
    ensure_keycloak_proxy(realm)
    token = fetch_token()
    presets = json.loads(PRESETS.read_text(encoding="utf-8"))
    present = existing_reference_names(base_url, token)
    needed = [p for p in presets if p["referenceName"] not in present]
    if needed:
        print(f"Importing {len(needed)} schema preset(s)…")
        import_presets(base_url, token, needed)

    by_ref = schemas_by_reference_name(base_url, token)
    for preset in presets:
        ref = preset["referenceName"]
        desired = _normalize_json(preset["JSON"])
        for row in by_ref.get(ref, []):
            if not row.get("id"):
                continue
            schema_id = str(row["id"])
            current = row.get("JSON")
            if current is None or _normalize_json(current) != desired:
                refresh_preset_synth_json(
                    base_url, token, schema_id, preset["JSON"], label=f"{ref} ({schema_id[:8]}…)"
                )

    if not needed:
        print(
            "GeoTwin schema presets present; synth JSON refreshed on every row "
            "with a matching referenceName."
        )
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())