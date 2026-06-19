from __future__ import annotations

from typing import Any

from sources.auth import build_api_key_header
from sources.client import create_http_client, get_json, post_json
from sources.config import CkanSettings, get_ckan_settings
from sources.ckan.models import CkanPackage, CkanResource, CkanSearchResult
from sources.exceptions import SourceNotConfiguredError

SOURCE_NAME = "CKAN"


def ckan_is_configured(settings: CkanSettings | None = None) -> bool:
    return (settings or get_ckan_settings()).is_configured


def _require_configured(settings: CkanSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError("CKAN is not configured (set CKAN_BASE_URL)")


def _auth_headers(settings: CkanSettings) -> dict[str, str]:
    if settings.api_key:
        return build_api_key_header(settings.api_key, header_name="Authorization")
    return {}


def _parse_package(item: dict[str, Any]) -> CkanPackage:
    resources = [
        CkanResource(
            id=resource.get("id"),
            name=resource.get("name"),
            format=resource.get("format"),
            url=resource.get("url"),
        )
        for resource in item.get("resources") or []
        if isinstance(resource, dict)
    ]
    organization = item.get("organization")
    org_name = None
    if isinstance(organization, dict):
        org_name = organization.get("name") or organization.get("title")
    elif isinstance(organization, str):
        org_name = organization

    return CkanPackage(
        id=str(item.get("id") or item.get("name") or ""),
        name=str(item.get("name") or ""),
        title=item.get("title"),
        notes=item.get("notes"),
        organization=org_name,
        tags=[
            str(tag.get("name"))
            for tag in item.get("tags") or []
            if isinstance(tag, dict) and tag.get("name")
        ],
        resources=resources,
        metadata_created=item.get("metadata_created"),
        metadata_modified=item.get("metadata_modified"),
    )


async def _action(
    action: str,
    *,
    payload: dict[str, Any] | None = None,
    settings: CkanSettings,
) -> Any:
    async with create_http_client(
        base_url=settings.base_url,
        timeout=settings.timeout,
        headers=_auth_headers(settings),
    ) as client:
        result = await post_json(
            client,
            f"/api/3/action/{action}",
            source_name=SOURCE_NAME,
            json=payload or {},
        )

    if isinstance(result, dict) and result.get("success") is False:
        error = result.get("error") or {}
        message = error.get("message") if isinstance(error, dict) else str(error)
        raise SourceNotConfiguredError(f"CKAN action {action} failed: {message}")

    if isinstance(result, dict):
        return result.get("result")
    return result


async def package_search(
    query: str,
    *,
    rows: int = 20,
    settings: CkanSettings | None = None,
) -> CkanSearchResult:
    cfg = settings or get_ckan_settings()
    _require_configured(cfg)

    result = await _action(
        "package_search",
        payload={"q": query, "rows": rows},
        settings=cfg,
    )
    if not isinstance(result, dict):
        return CkanSearchResult()

    packages = [
        _parse_package(item)
        for item in result.get("results") or []
        if isinstance(item, dict)
    ]
    return CkanSearchResult(count=int(result.get("count") or 0), packages=packages)


async def package_show(
    package_id: str,
    *,
    settings: CkanSettings | None = None,
) -> CkanPackage:
    cfg = settings or get_ckan_settings()
    _require_configured(cfg)

    result = await _action(
        "package_show",
        payload={"id": package_id},
        settings=cfg,
    )
    if not isinstance(result, dict):
        raise SourceNotConfiguredError(f"CKAN package_show returned no data for {package_id}")
    return _parse_package(result)


async def organization_list(
    *,
    settings: CkanSettings | None = None,
) -> list[str]:
    cfg = settings or get_ckan_settings()
    _require_configured(cfg)

    result = await _action("organization_list", settings=cfg)
    if isinstance(result, list):
        return [str(item) for item in result]
    return []


async def ping_ckan(settings: CkanSettings | None = None) -> None:
    cfg = settings or get_ckan_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.base_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        await get_json(client, "/api/3/action/status_show", source_name=SOURCE_NAME)
