"""Async client for EDC Management API v3 (MVD-compatible paths)."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from sharing.edc.settings import EdcSettings, get_edc_settings

logger = logging.getLogger(__name__)

MANAGEMENT_PREFIX = "/management/v3"


class EdcClientError(RuntimeError):
    """EDC management call failed."""


class EdcManagementClient:
    def __init__(self, settings: EdcSettings | None = None) -> None:
        self._settings = settings or get_edc_settings()
        base = self._settings.management_url
        if not base:
            raise EdcClientError("EDC_MANAGEMENT_URL is not configured")
        self._base_url = base.rstrip("/")

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._settings.api_key:
            headers["X-Api-Key"] = self._settings.api_key
        return headers

    async def ping(self) -> bool:
        async with httpx.AsyncClient(timeout=5.0) as client:
            for path in ("/check/health", f"{MANAGEMENT_PREFIX}/dataplanes"):
                try:
                    response = await client.get(
                        f"{self._base_url}{path}",
                        headers=self._headers(),
                    )
                    if response.status_code < 500:
                        return True
                except httpx.HTTPError:
                    continue
        return False

    async def upsert_asset(
        self,
        asset_id: str,
        *,
        name: str,
        description: str,
        http_base_url: str,
    ) -> dict[str, Any]:
        body = {
            "@context": {"@vocab": "https://w3id.org/edc/v0.0.1/ns/"},
            "@type": "Asset",
            "@id": asset_id,
            "properties": {
                "name": name,
                "description": description,
                "contenttype": "application/json",
            },
            "dataAddress": {
                "@type": "DataAddress",
                "type": "HttpData",
                "baseUrl": http_base_url.rstrip("/"),
            },
        }
        return await self._post(f"{MANAGEMENT_PREFIX}/assets", body)

    async def upsert_contract_definition(
        self,
        definition_id: str,
        *,
        asset_id: str,
        access_policy: dict[str, Any],
        contract_policy: dict[str, Any],
    ) -> dict[str, Any]:
        body = {
            "@context": {"@vocab": "https://w3id.org/edc/v0.0.1/ns/"},
            "@type": "ContractDefinition",
            "@id": definition_id,
            "accessPolicyId": definition_id,
            "contractPolicyId": definition_id,
            "assetsSelector": [
                {
                    "operandLeft": "https://w3id.org/edc/v0.0.1/ns/id",
                    "operator": "=",
                    "operandRight": asset_id,
                }
            ],
            "policy": contract_policy,
            "accessPolicy": access_policy,
        }
        return await self._post(f"{MANAGEMENT_PREFIX}/contractdefinitions", body)

    async def create_contract_negotiation(
        self,
        *,
        asset_id: str,
        counterparty_id: str,
        counterparty_address: str,
        policy: dict[str, Any],
    ) -> dict[str, Any]:
        body = {
            "@context": {"@vocab": "https://w3id.org/edc/v0.0.1/ns/"},
            "@type": "ContractRequest",
            "counterPartyAddress": counterparty_address,
            "counterPartyId": counterparty_id,
            "protocol": "dataspace-protocol-http",
            "policy": policy,
            "assetId": asset_id,
        }
        return await self._post(f"{MANAGEMENT_PREFIX}/contractnegotiations", body)

    async def terminate_agreement(self, agreement_id: str) -> None:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.delete(
                f"{self._base_url}{MANAGEMENT_PREFIX}/contractagreements/{agreement_id}",
                headers=self._headers(),
            )
            if response.status_code not in {200, 204, 404}:
                raise EdcClientError(
                    f"terminate agreement failed: {response.status_code} {response.text}"
                )

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._base_url}{path}",
                headers=self._headers(),
                json=body,
            )
        if response.status_code >= 400:
            raise EdcClientError(f"POST {path} failed: {response.status_code} {response.text}")
        return response.json()