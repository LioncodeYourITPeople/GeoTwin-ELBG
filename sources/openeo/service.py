from __future__ import annotations

import asyncio
from typing import Any

import httpx

from sources.auth import OAuth2Token, fetch_oauth2_client_credentials
from sources.client import create_http_client, get_json, post_json
from sources.config import OpenEoSettings, get_openeo_settings
from sources.exceptions import SourceNotConfiguredError, SourceOperationError
from sources.openeo.models import (
    OpenEoCollection,
    OpenEoJob,
    OpenEoJobAsset,
    OpenEoJobResult,
    OpenEoProcessGraph,
)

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


def _parse_job(job_id: str, payload: dict[str, Any]) -> OpenEoJob:
    return OpenEoJob(
        job_id=job_id,
        status=str(payload.get("status") or "unknown"),
        created=payload.get("created"),
        raw=payload,
    )


def _parse_assets(payload: Any) -> list[OpenEoJobAsset]:
    assets: list[OpenEoJobAsset] = []
    if not isinstance(payload, dict):
        return assets

    raw_assets = payload.get("assets")
    if isinstance(raw_assets, dict):
        for key, value in raw_assets.items():
            if isinstance(value, dict) and value.get("href"):
                assets.append(
                    OpenEoJobAsset(
                        href=str(value["href"]),
                        title=value.get("title") or key,
                        media_type=value.get("type"),
                        roles=value.get("roles") or [],
                    ),
                )
        return assets

    if isinstance(raw_assets, list):
        for item in raw_assets:
            if isinstance(item, dict) and item.get("href"):
                assets.append(
                    OpenEoJobAsset(
                        href=str(item["href"]),
                        title=item.get("title"),
                        media_type=item.get("type"),
                        roles=item.get("roles") or [],
                    ),
                )
    return assets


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

    return _parse_job(job_id, payload if isinstance(payload, dict) else {})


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

    return _parse_job(job_id, payload if isinstance(payload, dict) else {})


async def cancel_job(
    job_id: str,
    *,
    settings: OpenEoSettings | None = None,
) -> OpenEoJob:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    token = await get_access_token(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await post_json(
            client,
            f"/jobs/{job_id}/cancel",
            source_name=SOURCE_NAME,
            json={},
            headers=token.authorization_header(),
        )

    return _parse_job(job_id, payload if isinstance(payload, dict) else {})


async def list_job_results(
    job_id: str,
    *,
    settings: OpenEoSettings | None = None,
) -> OpenEoJobResult:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    token = await get_access_token(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await get_json(
            client,
            f"/jobs/{job_id}/results",
            source_name=SOURCE_NAME,
            headers=token.authorization_header(),
        )

    raw = payload if isinstance(payload, dict) else {}
    return OpenEoJobResult(
        job_id=job_id,
        assets=_parse_assets(raw),
        raw=raw,
    )


async def download_job_asset(
    url: str,
    *,
    settings: OpenEoSettings | None = None,
) -> bytes:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    token = await get_access_token(cfg)

    async with create_http_client(timeout=cfg.timeout) as client:
        response = await client.get(url, headers=token.authorization_header())
        if response.status_code >= 400:
            raise SourceOperationError(
                f"openEO asset download failed ({response.status_code}): {response.text[:200]}",
            )
        return response.content


async def poll_job_until_done(
    job_id: str,
    *,
    interval: float = 30.0,
    timeout: float = 3600.0,
    settings: OpenEoSettings | None = None,
) -> OpenEoJob:
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        job = await get_job(job_id, settings=settings)
        if job.is_terminal:
            if not job.is_success:
                raise SourceOperationError(
                    f"openEO job {job_id} finished with status {job.status}",
                )
            return job
        if asyncio.get_running_loop().time() >= deadline:
            raise SourceOperationError(f"openEO job {job_id} timed out after {timeout}s")
        await asyncio.sleep(interval)


async def ping_openeo(settings: OpenEoSettings | None = None) -> None:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        await get_json(client, "/", source_name=SOURCE_NAME)
