from __future__ import annotations

from typing import Any

import httpx

from sources.auth import build_private_token_header
from sources.cams.models import CamsDataset, CamsRetrieveRequest, CamsTask
from sources.client import create_http_client, get_json, post_json, raise_for_response
from sources.config import CamsSettings, get_cams_settings
from sources.exceptions import SourceNotConfiguredError, SourceOperationError

SOURCE_NAME = "CAMS"


def cams_is_configured(settings: CamsSettings | None = None) -> bool:
    return (settings or get_cams_settings()).is_configured


def _require_configured(settings: CamsSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError(
            "CAMS is not configured (set CAMS_API_KEY from Copernicus ADS)",
        )


def _auth_headers(settings: CamsSettings) -> dict[str, str]:
    assert settings.api_key
    return build_private_token_header(settings.api_key)


async def list_datasets(settings: CamsSettings | None = None) -> list[CamsDataset]:
    cfg = settings or get_cams_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.api_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        payload = await get_json(client, "/v2/resources", source_name=SOURCE_NAME)

    datasets: list[CamsDataset] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict):
            continue
        dataset_id = item.get("name") or item.get("id")
        if dataset_id:
            datasets.append(
                CamsDataset(id=str(dataset_id), title=item.get("title")),
            )
    return datasets


async def submit_retrieve(
    request: CamsRetrieveRequest,
    *,
    settings: CamsSettings | None = None,
) -> CamsTask:
    cfg = settings or get_cams_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.api_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        payload = await post_json(
            client,
            f"/v2/resources/{request.dataset}",
            source_name=SOURCE_NAME,
            json=request.to_ads_request(),
        )

    task_id = str(payload.get("task_id") or payload.get("request_id") or "")
    if not task_id:
        raise SourceOperationError("CAMS retrieve response did not include task_id")

    return CamsTask(
        task_id=task_id,
        status=str(payload.get("status") or "accepted"),
        dataset=request.dataset,
        result=payload,
    )


async def get_task(
    task_id: str,
    *,
    settings: CamsSettings | None = None,
) -> CamsTask:
    cfg = settings or get_cams_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.api_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        payload = await get_json(
            client,
            f"/v2/tasks/{task_id}",
            source_name=SOURCE_NAME,
        )

    return CamsTask(
        task_id=task_id,
        status=str(payload.get("status") or "unknown"),
        result=payload if isinstance(payload, dict) else None,
    )


async def ping_cams(settings: CamsSettings | None = None) -> None:
    cfg = settings or get_cams_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.api_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        response = await client.get("/v2/resources", params={"limit": 1})
    raise_for_response(response, source_name=SOURCE_NAME)
