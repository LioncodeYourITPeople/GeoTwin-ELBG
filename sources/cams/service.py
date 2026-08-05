from __future__ import annotations

import asyncio
import logging
import time
from typing import Any
from urllib.parse import urljoin

from sources.auth import build_private_token_header
from sources.cams.api_paths import catalogue_path, profiles_path, retrieve_path
from sources.cams.models import (
    CamsDataset,
    CamsObservation,
    CamsRetrieveRequest,
    CamsTask,
    build_pilot_meteorology_requests,
    build_pilot_pollutant_requests,
    observed_at_from_request,
)
from sources.cams.parser import merge_cams_observations, parse_pilot_observations
from sources.client import create_http_client, get_json, post_json
from sources.config import CamsSettings, get_cams_settings
from sources.exceptions import SourceNotConfiguredError, SourceOperationError

SOURCE_NAME = "CAMS"
logger = logging.getLogger(__name__)


def cams_is_configured(settings: CamsSettings | None = None) -> bool:
    return (settings or get_cams_settings()).is_configured


def _require_configured(settings: CamsSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError(
            "CAMS is not configured (set CAMS_API_KEY to your ADS personal access token)",
        )


def _normalize_api_key(api_key: str) -> str:
    """ADS keys no longer use the legacy ``<uid>:`` prefix."""
    if ":" in api_key:
        _prefix, token = api_key.split(":", 1)
        if token.strip():
            return token.strip()
    return api_key.strip()


def _auth_headers(settings: CamsSettings) -> dict[str, str]:
    assert settings.api_key
    return build_private_token_header(_normalize_api_key(settings.api_key))


def _extract_error(payload: dict[str, Any]) -> str | None:
    for key in ("detail", "title", "traceback"):
        if payload.get(key):
            return str(payload[key])
    error = payload.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or error.get("reason") or error)
    if error:
        return str(error)
    return None


def _link_href(payload: dict[str, Any], rel: str) -> str | None:
    for link in payload.get("links", []):
        if isinstance(link, dict) and link.get("rel") == rel and link.get("href"):
            return str(link["href"])
    return None


def _task_id_from_payload(payload: dict[str, Any]) -> str:
    for key in ("jobID", "request_id", "task_id"):
        if payload.get(key):
            return str(payload[key])

    monitor_href = _link_href(payload, "monitor") or _link_href(payload, "self")
    if monitor_href:
        return monitor_href.rstrip("/").rsplit("/", maxsplit=1)[-1]

    raise SourceOperationError("CAMS retrieve response did not include a job id")


def _task_from_payload(
    payload: dict[str, Any],
    task_id: str,
    *,
    dataset: str | None = None,
) -> CamsTask:
    return CamsTask(
        task_id=task_id,
        state=str(payload.get("status") or payload.get("state") or "unknown"),
        dataset=dataset,
        location=_link_href(payload, "results"),
        error=_extract_error(payload),
        result=payload,
    )


def _resolve_location(location: str, base_url: str) -> str:
    if location.startswith("http://") or location.startswith("https://"):
        return location
    return urljoin(f"{base_url.rstrip('/')}/", location.lstrip("/"))


def _raise_cams_operation_error(status_code: int, detail: str) -> None:
    lowered = detail.lower()
    if "endpoint not found" in lowered or "outdated api endpoint" in lowered:
        raise SourceOperationError(
            "CAMS API endpoint not found. Ensure CAMS_API_URL is "
            "https://ads.atmosphere.copernicus.eu/api and CAMS_API_KEY is your "
            "current ADS personal access token (without the legacy uid: prefix).",
        )
    if "licence" in lowered or "license" in lowered:
        raise SourceOperationError(
            "CAMS dataset licence not accepted. Open the dataset on ADS and accept "
            "the Terms of Use before using the API: "
            "https://ads.atmosphere.copernicus.eu/",
        )
    raise SourceOperationError(
        f"{SOURCE_NAME} request failed ({status_code}): {detail}",
    )


async def list_datasets(settings: CamsSettings | None = None) -> list[CamsDataset]:
    cfg = settings or get_cams_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.api_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        payload = await get_json(
            client,
            catalogue_path("/datasets"),
            source_name=SOURCE_NAME,
            params={"limit": 100},
        )

    datasets: list[CamsDataset] = []
    collections = payload.get("collections", []) if isinstance(payload, dict) else payload
    for item in collections if isinstance(collections, list) else []:
        if not isinstance(item, dict):
            continue
        dataset_id = item.get("id") or item.get("name")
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
        try:
            payload = await post_json(
                client,
                retrieve_path(f"/processes/{request.dataset}/execution"),
                source_name=SOURCE_NAME,
                json={"inputs": request.to_ads_request()},
            )
        except SourceOperationError as exc:
            message = str(exc)
            if "request failed" in message:
                _raise_cams_operation_error(400, message.split(": ", 1)[-1])
            raise

    if not isinstance(payload, dict):
        raise SourceOperationError("CAMS retrieve response was not a JSON object")

    task_id = _task_id_from_payload(payload)
    return _task_from_payload(payload, task_id, dataset=request.dataset)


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
            retrieve_path(f"/jobs/{task_id}"),
            source_name=SOURCE_NAME,
        )

    if not isinstance(payload, dict):
        raise SourceOperationError("CAMS task response was not a JSON object")

    return _task_from_payload(payload, task_id)


async def wait_for_task(
    task_id: str,
    *,
    settings: CamsSettings | None = None,
    poll_interval: float = 10.0,
    timeout: float = 600.0,
    grace_polls: int = 3,
) -> CamsTask:
    """Poll ADS until the retrieve job completes or fails.

    ``grace_polls`` performs extra status checks after the main deadline so
    slow-but-successful jobs are not abandoned when they finish seconds late.
    """
    started = time.monotonic()
    deadline = started + timeout
    last_log = started

    while time.monotonic() < deadline:
        task = await get_task(task_id, settings=settings)
        if task.is_complete:
            return task
        if task.is_failed:
            raise SourceOperationError(
                task.error or f"CAMS task {task_id} failed with state {task.state}",
            )

        now = time.monotonic()
        if now - last_log >= 60.0:
            logger.info(
                "CAMS task %s still %s (%.0fs elapsed, timeout %.0fs)",
                task_id,
                task.state,
                now - started,
                timeout,
            )
            last_log = now
        await asyncio.sleep(poll_interval)

    for attempt in range(max(0, grace_polls)):
        task = await get_task(task_id, settings=settings)
        if task.is_complete:
            logger.info(
                "CAMS task %s completed during grace poll %d/%d",
                task_id,
                attempt + 1,
                grace_polls,
            )
            return task
        if task.is_failed:
            raise SourceOperationError(
                task.error or f"CAMS task {task_id} failed with state {task.state}",
            )
        if attempt + 1 < grace_polls:
            await asyncio.sleep(poll_interval)

    raise SourceOperationError(f"CAMS task {task_id} timed out after {timeout:.0f}s")


async def download_task(
    task: CamsTask,
    *,
    settings: CamsSettings | None = None,
) -> bytes:
    cfg = settings or get_cams_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.api_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        results_payload = await get_json(
            client,
            retrieve_path(f"/jobs/{task.task_id}/results"),
            source_name=SOURCE_NAME,
        )

    if not isinstance(results_payload, dict):
        raise SourceOperationError("CAMS results response was not a JSON object")

    asset = results_payload.get("asset", {})
    value = asset.get("value", {}) if isinstance(asset, dict) else {}
    href = value.get("href") if isinstance(value, dict) else None
    if not href:
        raise SourceOperationError("CAMS results did not include a download location")

    download_url = _resolve_location(str(href), cfg.api_url)
    async with create_http_client(
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        response = await client.get(download_url)

    if response.status_code >= 400:
        _raise_cams_operation_error(response.status_code, response.text.strip())

    return response.content


async def retrieve_bytes(
    request: CamsRetrieveRequest,
    *,
    settings: CamsSettings | None = None,
    poll_interval: float = 10.0,
    timeout: float = 600.0,
) -> bytes:
    submitted = await submit_retrieve(request, settings=settings)
    completed = await wait_for_task(
        submitted.task_id,
        settings=settings,
        poll_interval=poll_interval,
        timeout=timeout,
    )
    return await download_task(completed, settings=settings)


async def fetch_pilot_observations(
    *,
    settings: CamsSettings | None = None,
    request: CamsRetrieveRequest | None = None,
    date: str | None = None,
    time: str | None = None,
    poll_interval: float = 10.0,
    timeout: float = 600.0,
) -> list[CamsObservation]:
    """Retrieve CAMS forecast data for pilot municipalities and sample pollutants."""
    cfg = settings or get_cams_settings()
    retrieve_requests = (
        [request]
        if request
        else build_pilot_pollutant_requests(date=date, time=time)
    )

    observations: list[CamsObservation] | None = None
    for retrieve_request in retrieve_requests:
        payload = await retrieve_bytes(
            retrieve_request,
            settings=cfg,
            poll_interval=poll_interval,
            timeout=timeout,
        )
        batch = parse_pilot_observations(
            payload,
            observed_at=observed_at_from_request(retrieve_request),
        )
        observations = (
            batch if observations is None else merge_cams_observations(observations, batch)
        )

    assert observations is not None
    return observations


async def fetch_pilot_meteorology(
    *,
    settings: CamsSettings | None = None,
    request: CamsRetrieveRequest | None = None,
    date: str | None = None,
    time: str | None = None,
    observed_at: datetime | None = None,
    poll_interval: float = 10.0,
    timeout: float = 600.0,
) -> list[dict[str, Any]]:
    """Retrieve CAMS meteorology for pilot municipalities."""
    from sources.cams.parser import merge_meteorology_rows, parse_pilot_meteorology

    cfg = settings or get_cams_settings()
    retrieve_requests = (
        [request]
        if request
        else build_pilot_meteorology_requests(date=date, time=time)
    )

    rows: list[dict[str, Any]] | None = None
    for retrieve_request in retrieve_requests:
        payload = await retrieve_bytes(
            retrieve_request,
            settings=cfg,
            poll_interval=poll_interval,
            timeout=timeout,
        )
        timestamp = observed_at or observed_at_from_request(retrieve_request)
        batch = parse_pilot_meteorology(payload, observed_at=timestamp)
        rows = batch if rows is None else merge_meteorology_rows(rows, batch)

    assert rows is not None
    return rows


async def ping_cams(settings: CamsSettings | None = None) -> None:
    cfg = settings or get_cams_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.api_url,
        timeout=cfg.timeout,
        headers=_auth_headers(cfg),
    ) as client:
        response = await client.post(profiles_path("/account/verification/pat"))

    if response.status_code >= 400:
        _raise_cams_operation_error(response.status_code, response.text.strip())
