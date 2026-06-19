from __future__ import annotations

from typing import Any

import httpx

from sources.auth import OAuth2Token, fetch_oauth2_client_credentials
from sources.client import create_http_client, get_json, post_json
from sources.config import OpenEoSettings, get_openeo_settings
from sources.exceptions import SourceNotConfiguredError, SourceOperationError
from sources.openeo.models import OpenEoCollection, OpenEoJob, OpenEoProcessGraph

SOURCE_NAME = "openEO"


def openeo_is_configured(settings: OpenEoSettings | None = None) -> bool:
    return (settings or get_openeo_settings()).is_configured


def _require_configured(settings: OpenEoSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError(
            "openEO is not configured (set OPENEO_BASE_URL, CDSE_CLIENT_ID, CDSE_CLIENT_SECRET)",
        )


async def get_access_token(
    settings: OpenEoSettings | None = None,
    *,
    client: httpx.AsyncClient | None = None,
) -> OAuth2Token:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    assert cfg.client_id and cfg.client_secret
    return await fetch_oauth2_client_credentials(
        token_url=cfg.token_url,
        client_id=cfg.client_id,
        client_secret=cfg.client_secret,
        client=client,
    )


def _parse_collection(item: dict[str, Any]) -> OpenEoCollection:
    return OpenEoCollection(
        id=str(item.get("id") or item.get("collection_id") or ""),
        title=item.get("title"),
        description=item.get("description"),
        extent=item.get("extent") or {},
        bands=item.get("bands") or item.get("cube:dimensions", {}).get("bands", {}).get("values", []),
    )


async def list_collections(
    *,
    settings: OpenEoSettings | None = None,
) -> list[OpenEoCollection]:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    token = await get_access_token(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await get_json(
            client,
            "/collections",
            source_name=SOURCE_NAME,
            headers=token.authorization_header(),
        )

    collections: list[OpenEoCollection] = []
    for item in payload.get("collections") if isinstance(payload, dict) else []:
        if isinstance(item, dict):
            collections.append(_parse_collection(item))
    return collections


async def create_batch_job(
    process_graph: OpenEoProcessGraph,
    *,
    title: str = "geotwin-job",
    settings: OpenEoSettings | None = None,
) -> OpenEoJob:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    token = await get_access_token(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await post_json(
            client,
            "/jobs",
            source_name=SOURCE_NAME,
            json={
                "process": process_graph.to_payload(),
                "title": title,
            },
            headers=token.authorization_header(),
        )

    job_id = str(payload.get("id") or payload.get("job_id") or "")
    if not job_id:
        raise SourceOperationError("openEO job response did not include job id")

    return OpenEoJob(
        job_id=job_id,
        status=str(payload.get("status") or "created"),
        created=payload.get("created"),
        raw=payload if isinstance(payload, dict) else {},
    )


async def get_job(
    job_id: str,
    *,
    settings: OpenEoSettings | None = None,
) -> OpenEoJob:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    token = await get_access_token(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await get_json(
            client,
            f"/jobs/{job_id}",
            source_name=SOURCE_NAME,
            headers=token.authorization_header(),
        )

    return OpenEoJob(
        job_id=job_id,
        status=str(payload.get("status") or "unknown"),
        created=payload.get("created"),
        raw=payload if isinstance(payload, dict) else {},
    )


async def ping_openeo(settings: OpenEoSettings | None = None) -> None:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        await get_json(client, "/", source_name=SOURCE_NAME)
