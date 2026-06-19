from __future__ import annotations

from typing import Any

import httpx

from sources.auth import OAuth2Token, fetch_oauth2_client_credentials
from sources.client import create_http_client, post_json, raise_for_response
from sources.config import CopernicusSettings, get_copernicus_settings
from sources.copernicus.models import StacAsset, StacItem, StacLink, StacSearchResult
from sources.exceptions import SourceNotConfiguredError
from sources.models import GeoBBox, TimeRange

SOURCE_NAME = "Copernicus Data Space"

SENTINEL_2_COLLECTION = "sentinel-2-l2a"
SENTINEL_5P_COLLECTION = "sentinel-5p"


def copernicus_is_configured(settings: CopernicusSettings | None = None) -> bool:
    return (settings or get_copernicus_settings()).is_configured


def _require_configured(settings: CopernicusSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError(
            "Copernicus Data Space is not configured (set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET)",
        )


async def get_access_token(
    settings: CopernicusSettings | None = None,
    *,
    client: httpx.AsyncClient | None = None,
) -> OAuth2Token:
    cfg = settings or get_copernicus_settings()
    _require_configured(cfg)
    assert cfg.client_id and cfg.client_secret
    return await fetch_oauth2_client_credentials(
        token_url=cfg.token_url,
        client_id=cfg.client_id,
        client_secret=cfg.client_secret,
        client=client,
    )


def _parse_stac_item(item: dict[str, Any]) -> StacItem:
    assets: dict[str, StacAsset] = {}
    for name, asset in (item.get("assets") or {}).items():
        if not isinstance(asset, dict):
            continue
        assets[str(name)] = StacAsset(
            href=str(asset.get("href") or ""),
            title=asset.get("title"),
            media_type=asset.get("type"),
        )

    links = [
        StacLink(rel=str(link.get("rel") or ""), href=str(link.get("href") or ""), type=link.get("type"))
        for link in item.get("links") or []
        if isinstance(link, dict)
    ]

    return StacItem(
        id=str(item.get("id") or ""),
        collection=item.get("collection"),
        datetime=item.get("properties", {}).get("datetime") if isinstance(item.get("properties"), dict) else item.get("datetime"),
        bbox=[float(v) for v in item.get("bbox") or []],
        assets=assets,
        properties=item.get("properties") or {},
        links=links,
    )


async def search_stac(
    *,
    collections: list[str],
    bbox: GeoBBox | None = None,
    time_range: TimeRange | None = None,
    limit: int = 20,
    settings: CopernicusSettings | None = None,
) -> StacSearchResult:
    cfg = settings or get_copernicus_settings()
    _require_configured(cfg)

    token = await get_access_token(cfg)
    body: dict[str, Any] = {
        "collections": collections,
        "limit": limit,
    }
    if bbox:
        body["bbox"] = bbox.to_stac_bbox()
    if time_range:
        body["datetime"] = time_range.to_iso_interval()

    async with create_http_client(base_url=cfg.stac_url, timeout=cfg.timeout) as client:
        payload = await post_json(
            client,
            "/search",
            source_name=SOURCE_NAME,
            json=body,
            headers=token.authorization_header(),
        )

    features = payload.get("features") if isinstance(payload, dict) else []
    items = [_parse_stac_item(feature) for feature in features or [] if isinstance(feature, dict)]
    return StacSearchResult(
        items=items,
        matched=payload.get("numberMatched"),
        returned=payload.get("numberReturned"),
    )


async def search_sentinel2(
    bbox: GeoBBox,
    time_range: TimeRange,
    *,
    limit: int = 20,
    settings: CopernicusSettings | None = None,
) -> StacSearchResult:
    return await search_stac(
        collections=[SENTINEL_2_COLLECTION],
        bbox=bbox,
        time_range=time_range,
        limit=limit,
        settings=settings,
    )


async def search_sentinel5p(
    bbox: GeoBBox,
    time_range: TimeRange,
    *,
    limit: int = 20,
    settings: CopernicusSettings | None = None,
) -> StacSearchResult:
    return await search_stac(
        collections=[SENTINEL_5P_COLLECTION],
        bbox=bbox,
        time_range=time_range,
        limit=limit,
        settings=settings,
    )


async def ping_copernicus(settings: CopernicusSettings | None = None) -> None:
    cfg = settings or get_copernicus_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.stac_url, timeout=cfg.timeout) as client:
        response = await client.get("/")
    raise_for_response(response, source_name=SOURCE_NAME)
