from __future__ import annotations

from typing import Any

from sources.auth import build_api_key_header
from sources.client import create_http_client, get_json, raise_for_response
from sources.config import EdcSettings, get_edc_settings
from sources.edc.models import EdcAsset, EdcCatalog
from sources.exceptions import SourceNotConfiguredError

SOURCE_NAME = "Eclipse Dataspace Connector"


def edc_is_configured(settings: EdcSettings | None = None) -> bool:
    return (settings or get_edc_settings()).is_configured


def _require_configured(settings: EdcSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError("EDC is not configured (set EDC_MANAGEMENT_URL)")


def _auth_headers(settings: EdcSettings) -> dict[str, str]:
    if settings.api_key:
        return build_api_key_header(settings.api_key, header_name="X-Api-Key")
    return {}


def _parse_asset(item: dict[str, Any]) -> EdcAsset:
    properties = item.get("properties") or item.get("@properties") or {}
    data_address = item.get("dataAddress") or item.get("data_address") or {}
    asset_id = (
        item.get("id")
        or item.get("@id")
        or properties.get("id")
        or properties.get("asset:id")
        or ""
    )
    return EdcAsset(
        id=str(asset_id),
        properties=properties if isinstance(properties, dict) else {},
        data_address=data_address if isinstance(data_address, dict) else {},
    )


async def list_assets(settings: EdcSettings | None = None) -> EdcCatalog:
    cfg = settings or get_edc_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.management_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        payload = await get_json(client, "/assets", source_name=SOURCE_NAME)

    assets: list[EdcAsset] = []
    if isinstance(payload, list):
        assets = [_parse_asset(item) for item in payload if isinstance(item, dict)]
    elif isinstance(payload, dict):
        for key in ("assets", "items", "results"):
            value = payload.get(key)
            if isinstance(value, list):
                assets = [_parse_asset(item) for item in value if isinstance(item, dict)]
                break

    return EdcCatalog(assets=assets, raw=payload if isinstance(payload, dict) else {})


async def ping_edc(settings: EdcSettings | None = None) -> None:
    cfg = settings or get_edc_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.management_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        for path in ("/health", "/management/health", "/"):
            response = await client.get(path)
            if response.status_code < 400:
                return
        raise_for_response(response, source_name=SOURCE_NAME)
