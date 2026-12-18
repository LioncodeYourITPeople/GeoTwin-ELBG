"""HTTP client for the EU LDT Data Modeller API."""

from __future__ import annotations

import asyncio
import json
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

import httpx

from sources.client import create_http_client, response_detail
from sources.data_modeller.config import (
    DM_BACKEND_CONTAINER,
    DataModellerSettings,
    get_data_modeller_settings,
)
from sources.exceptions import SourceNotConfiguredError, SourceOperationError


class DataModellerClient:
    def __init__(self, settings: DataModellerSettings | None = None) -> None:
        self._settings = settings or get_data_modeller_settings()
        if not self._settings.is_configured:
            raise SourceNotConfiguredError(
                "Data Modeller is not configured (set DM_API_URL and DM_SEED_USERNAME / DM_SEED_PASSWORD)",
            )

    @property
    def base_url(self) -> str:
        return self._settings.api_url.rstrip("/")

    async def ping_live(self) -> bool:
        url = f"{self.base_url}/api/v1/health/live"
        try:
            async with create_http_client(timeout=5.0) as client:
                response = await client.get(url)
                return response.status_code == 200
        except httpx.HTTPError:
            return False

    async def wait_for_health(self, timeout_sec: float = 120.0) -> None:
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            if await self.ping_live():
                return
            await asyncio.sleep(2)
        raise SourceOperationError(
            f"Data Modeller API not healthy at {self.base_url}/api/v1/health/live",
        )

    def ensure_keycloak_proxy(self) -> None:
        """JWT verify inside dm-backend reaches Keycloak at http://localhost:8080 via socat."""
        realm = self._settings.seed_realm
        well_known = (
            f"http://127.0.0.1:8080/realms/{realm}/.well-known/openid-configuration"
        )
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
        raise SourceOperationError(
            "Data Modeller API cannot reach Keycloak (socat sidecar not attached). "
            "Run: make data-modeller.up",
        )

    async def fetch_access_token(self) -> str:
        keycloak = self._settings.keycloak_url.rstrip("/")
        token_url = (
            f"{keycloak}/realms/{self._settings.seed_realm}/protocol/openid-connect/token"
        )
        body = urllib.parse.urlencode(
            {
                "grant_type": "password",
                "client_id": self._settings.oidc_client_id,
                "username": self._settings.seed_username,
                "password": self._settings.seed_password,
                "scope": "openid profile email",
            },
        ).encode("utf-8")
        async with create_http_client(timeout=15.0) as client:
            response = await client.post(
                token_url,
                content=body,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            if response.status_code >= 400:
                raise SourceOperationError(
                    f"Keycloak token request failed ({response.status_code}): "
                    f"{response_detail(response)}",
                )
            payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise SourceOperationError("Keycloak did not return access_token")
        return str(token)

    async def _authed_request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        json_body: object | None = None,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        access = token or await self.fetch_access_token()
        hdrs = {"Authorization": f"Bearer {access}"}
        if headers:
            hdrs.update(headers)
        url = f"{self.base_url}{path}"
        async with create_http_client(timeout=self._settings.timeout) as client:
            return await client.request(
                method,
                url,
                json=json_body,
                content=content,
                headers=hdrs,
            )

    @staticmethod
    def schema_list_items(payload: object) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict):
            for key in ("content", "data", "items"):
                block = payload.get(key)
                if isinstance(block, list):
                    return [item for item in block if isinstance(item, dict)]
        return []

    async def list_schemas(self, *, token: str | None = None) -> list[dict[str, Any]]:
        response = await self._authed_request(
            "GET",
            "/api/v1/schemas?limit=200",
            token=token,
        )
        if response.status_code >= 400:
            raise SourceOperationError(
                f"Cannot list schemas ({response.status_code}): {response_detail(response)}",
            )
        return self.schema_list_items(response.json())

    async def schemas_by_reference_name(
        self,
        *,
        token: str | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        by_ref: dict[str, list[dict[str, Any]]] = {}
        for item in await self.list_schemas(token=token):
            ref = item.get("referenceName")
            if ref:
                by_ref.setdefault(str(ref), []).append(item)
        return by_ref

    async def resolve_schema_id(
        self,
        reference_name: str,
        *,
        token: str | None = None,
    ) -> str | None:
        row = await self.resolve_schema_row(reference_name, token=token)
        if row and row.get("id"):
            return str(row["id"])
        return None

    async def resolve_schema_row(
        self,
        reference_name: str,
        *,
        token: str | None = None,
    ) -> dict[str, Any] | None:
        rows = (await self.schemas_by_reference_name(token=token)).get(
            reference_name,
            [],
        )
        for row in rows:
            if row.get("id"):
                return row
        return None

    async def get_schema_by_id(
        self,
        schema_id: str,
        *,
        token: str | None = None,
    ) -> dict[str, Any]:
        response = await self._authed_request(
            "GET",
            f"/api/v1/schemas/{schema_id}",
            token=token,
        )
        if response.status_code >= 400:
            raise SourceOperationError(
                f"Cannot fetch schema ({response.status_code}): {response_detail(response)}",
            )
        payload = response.json()
        if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
            return payload["data"]
        if isinstance(payload, dict):
            return payload
        raise SourceOperationError("Unexpected schema response shape")

    async def approve_schema(
        self,
        schema_id: str,
        evaluation_score: int,
        *,
        token: str | None = None,
    ) -> dict[str, Any]:
        response = await self._authed_request(
            "PUT",
            f"/api/v1/schemas/{schema_id}/approve",
            token=token,
            json_body={"evaluationScore": evaluation_score},
        )
        if response.status_code >= 400:
            raise SourceOperationError(
                f"Schema approve failed ({response.status_code}): {response_detail(response)}",
            )
        payload = response.json()
        return payload if isinstance(payload, dict) else {}

    async def generate_records(
        self,
        schema_id: str,
        record_count: int,
        *,
        token: str | None = None,
    ) -> dict[str, list[Any]]:
        response = await self._authed_request(
            "POST",
            "/api/v1/data-generator",
            token=token,
            json_body={"schemaId": schema_id, "recordCount": record_count},
        )
        if response.status_code >= 400:
            raise SourceOperationError(
                f"Data generator failed ({response.status_code}): {response_detail(response)}",
            )
        payload = response.json()
        synthetic = payload.get("syntheticData")
        if not isinstance(synthetic, dict):
            raise SourceOperationError("Data Modeller returned no syntheticData object")
        return synthetic

    async def refresh_schema_json(
        self,
        schema_id: str,
        synth_json: object,
        *,
        token: str | None = None,
    ) -> None:
        response = await self._authed_request(
            "PUT",
            f"/api/v1/schemas/{schema_id}",
            token=token,
            json_body={"JSON": synth_json, "validate": False},
        )
        if response.status_code >= 400:
            raise SourceOperationError(
                f"Failed to refresh synth JSON ({response.status_code}): "
                f"{response_detail(response)}",
            )

    async def import_presets(
        self,
        presets: list[dict[str, Any]],
        *,
        token: str | None = None,
    ) -> str:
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
        response = await self._authed_request(
            "POST",
            "/api/v1/schemas/import/presets",
            token=token,
            content=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        if response.status_code not in (200, 201):
            raise SourceOperationError(
                f"Import failed ({response.status_code}): {response_detail(response)}",
            )
        return response.text


def normalize_json_blob(value: object) -> str:
    if isinstance(value, str):
        value = json.loads(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def sync_fetch_token(settings: DataModellerSettings | None = None) -> str:
    """Synchronous token fetch for CLI scripts (urllib, no event loop)."""
    cfg = settings or get_data_modeller_settings()
    keycloak = cfg.keycloak_url.rstrip("/")
    token_url = f"{keycloak}/realms/{cfg.seed_realm}/protocol/openid-connect/token"
    body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "client_id": cfg.oidc_client_id,
            "username": cfg.seed_username,
            "password": cfg.seed_password,
            "scope": "openid profile email",
        },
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
        raise SourceOperationError(
            f"Keycloak token request failed ({exc.code}): {detail}",
        ) from exc
    token = payload.get("access_token")
    if not token:
        raise SourceOperationError("Keycloak did not return access_token")
    return str(token)