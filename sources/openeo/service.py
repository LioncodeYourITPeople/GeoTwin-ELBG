from __future__ import annotations

import asyncio
from typing import Any

import httpx

from sources.auth import (
    OAuth2Token,
    fetch_oauth2_client_credentials,
    fetch_oauth2_refresh_token,
)
from sources.client import (
    create_http_client,
    get_json,
    parse_json_response,
    post_json,
    raise_for_response,
)
from sources.config import OpenEoSettings, get_http_retry_settings, get_openeo_settings
from sources.exceptions import SourceAuthError, SourceNotConfiguredError, SourceOperationError
from sources.openeo.models import (
    OpenEoCollection,
    OpenEoJob,
    OpenEoJobAsset,
    OpenEoJobResult,
    OpenEoProcessGraph,
)
from sources.retry import with_retry

SOURCE_NAME = "openEO"

_TOKEN_INVALID_HINT = (
    "CDSE openEO rejected the access token (TokenInvalid). "
    "Many Sentinel Hub OAuth clients mint a Keycloak token that STAC accepts "
    "but openEO rejects. Prefer an interactive refresh token: "
    "`make auth.openeo-login`, then set CDSE_REFRESH_TOKEN and "
    "OPENEO_OIDC_CLIENT_ID from the script output. "
    "Also use OPENEO_BASE_URL=https://openeo.dataspace.copernicus.eu/openeo/1.0 "
    "(not openeofed)."
)


def openeo_is_configured(settings: OpenEoSettings | None = None) -> bool:
    return (settings or get_openeo_settings()).is_configured


def _require_configured(settings: OpenEoSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError(
            "openEO is not configured (set OPENEO_BASE_URL plus either "
            "CDSE_CLIENT_ID+CDSE_CLIENT_SECRET or "
            "CDSE_REFRESH_TOKEN with OPENEO_OIDC_CLIENT_ID/CDSE_CLIENT_ID)",
        )


def _raise_auth_hint(exc: SourceOperationError) -> None:
    detail = str(exc).lower()
    if "403" in detail and (
        "token" in detail or "authoriz" in detail or "expired" in detail or "invalid" in detail
    ):
        raise SourceAuthError(f"{exc}\n{_TOKEN_INVALID_HINT}") from exc


def openeo_authorization_header(
    token: OAuth2Token,
    *,
    provider_id: str = "CDSE",
) -> dict[str, str]:
    """Build openEO API 1.0 Authorization header.

    openEO expects ``Bearer oidc/<provider_id>/<access_token>``, not a plain
    Bearer access token (see openEO Python client's ``OidcBearerAuth``).
    """
    provider = provider_id.strip() or "CDSE"
    return {"Authorization": f"Bearer oidc/{provider}/{token.access_token}"}


def _auth_headers(token: OAuth2Token, settings: OpenEoSettings) -> dict[str, str]:
    return openeo_authorization_header(token, provider_id=settings.oidc_provider_id)


async def get_access_token(
    settings: OpenEoSettings | None = None,
    *,
    client: httpx.AsyncClient | None = None,
) -> OAuth2Token:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    oauth_client_id = cfg.oauth_client_id
    assert oauth_client_id

    if cfg.refresh_token:
        return await fetch_oauth2_refresh_token(
            token_url=cfg.token_url,
            refresh_token=cfg.refresh_token,
            client_id=oauth_client_id,
            client_secret=cfg.client_secret if not cfg.oidc_client_id else None,
            scope=cfg.token_scope or "openid email",
            client=client,
        )

    assert cfg.client_secret
    return await fetch_oauth2_client_credentials(
        token_url=cfg.token_url,
        client_id=cfg.client_id or oauth_client_id,
        client_secret=cfg.client_secret,
        scope=cfg.token_scope,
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
            headers=_auth_headers(token, cfg),
        )

    collections: list[OpenEoCollection] = []
    for item in payload.get("collections") if isinstance(payload, dict) else []:
        if isinstance(item, dict):
            collections.append(_parse_collection(item))
    return collections


def _job_id_from_create_response(response: httpx.Response, payload: Any) -> str:
    """Extract batch job id from openEO create-job response.

    CDSE returns 201 with an empty body and the id in ``OpenEO-Identifier``
    (or occasionally ``Location``). Some backends also put ``id`` in JSON.
    """
    header_id = (response.headers.get("openeo-identifier") or "").strip()
    if header_id:
        return header_id

    location = (response.headers.get("location") or "").strip().rstrip("/")
    if location:
        return location.rsplit("/", maxsplit=1)[-1]

    if isinstance(payload, dict):
        body_id = payload.get("id") or payload.get("job_id")
        if body_id:
            return str(body_id)
    return ""


_STARTED_STATUSES = frozenset({"queued", "running", "finished"})
_ERROR_STATUSES = frozenset({"error", "canceled", "cancelled"})
_PERMANENT_START_MARKERS = (
    "datatype unknown",
    "no result node",
    "processgraph",
    "invalid process",
    "unknown process",
    "does not exist",
    "state error",
    "does not implement start",
    "not implement start",
)


def _is_permanent_start_failure(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in _PERMANENT_START_MARKERS)


def _parse_retry_after_header(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if not raw:
        return None
    try:
        return float(raw.strip())
    except ValueError:
        return None


def _job_status_summary(payload: dict[str, Any] | None) -> str:
    if not isinstance(payload, dict):
        return "unknown job status"
    status = str(payload.get("status") or "unknown")
    parts = [f"status={status}"]
    for key in ("message", "error", "title"):
        value = payload.get(key)
        if value:
            parts.append(f"{key}={value}")
    return ", ".join(parts)


async def _fetch_job_payload(
    client: httpx.AsyncClient,
    job_id: str,
    *,
    headers: dict[str, str],
) -> dict[str, Any]:
    payload = await get_json(
        client,
        f"/jobs/{job_id}",
        source_name=SOURCE_NAME,
        headers=headers,
    )
    return payload if isinstance(payload, dict) else {}


async def _fetch_job_log_messages(
    client: httpx.AsyncClient,
    job_id: str,
    *,
    headers: dict[str, str],
    limit: int = 5,
) -> list[str]:
    try:
        payload = await get_json(
            client,
            f"/jobs/{job_id}/logs",
            source_name=SOURCE_NAME,
            headers=headers,
        )
    except SourceOperationError:
        return []
    logs = payload.get("logs") if isinstance(payload, dict) else None
    if not isinstance(logs, list):
        return []
    messages: list[str] = []
    for entry in logs:
        if isinstance(entry, dict) and entry.get("message"):
            messages.append(str(entry["message"]))
        if len(messages) >= limit:
            break
    return messages


async def _raise_job_start_failure(
    client: httpx.AsyncClient,
    job_id: str,
    *,
    headers: dict[str, str],
    start_error: SourceOperationError,
) -> None:
    payload = await _fetch_job_payload(client, job_id, headers=headers)
    status = str(payload.get("status") or "").lower()
    if status in _STARTED_STATUSES:
        return
    log_messages = await _fetch_job_log_messages(client, job_id, headers=headers)
    detail = f"{start_error}; job {job_id} {_job_status_summary(payload)}"
    if log_messages:
        detail = f"{detail}; logs: {' | '.join(log_messages)}"
    raise SourceOperationError(
        detail,
        status_code=start_error.status_code,
        retryable=False,
    ) from start_error


async def _start_batch_job(
    client: httpx.AsyncClient,
    job_id: str,
    *,
    headers: dict[str, str],
) -> None:
    """POST /jobs/{id}/results with rate-limit aware retries.

    If start still fails after retries but the job is already queued/running,
    treat that as success (CDSE sometimes 429/500 after accepting the start).
    """
    from sources.client import response_detail

    # CDSE may asynchronously mark a job as error between create and start.
    pre = await _fetch_job_payload(client, job_id, headers=headers)
    pre_status = str(pre.get("status") or "").lower()
    if pre_status in _ERROR_STATUSES:
        log_messages = await _fetch_job_log_messages(client, job_id, headers=headers)
        detail = f"openEO job {job_id} is already in {_job_status_summary(pre)}"
        if log_messages:
            detail = f"{detail}; logs: {' | '.join(log_messages)}"
        raise SourceOperationError(detail, status_code=501, retryable=False)
    if pre_status in _STARTED_STATUSES:
        return

    retry = get_http_retry_settings()

    async def _request() -> None:
        response = await client.post(
            f"/jobs/{job_id}/results",
            json={},
            headers=headers,
        )
        # Already started / conflict — fine for our purposes.
        if response.status_code in {200, 202, 409}:
            return
        detail = response_detail(response)
        permanent = (
            response.status_code in {400, 401, 403, 404, 501}
            or _is_permanent_start_failure(detail)
        )
        raise SourceOperationError(
            f"{SOURCE_NAME} request failed ({response.status_code}): {detail}",
            status_code=response.status_code,
            retry_after=None if permanent else _parse_retry_after_header(response),
            retryable=False if permanent else None,
        )

    try:
        await with_retry(
            _request,
            max_attempts=max(retry.max_attempts, 8),
            base_delay=max(retry.base_delay, 5.0),
            max_delay=max(retry.max_delay, 120.0),
        )
    except SourceOperationError as exc:
        await _raise_job_start_failure(client, job_id, headers=headers, start_error=exc)


async def create_batch_job(
    process_graph: OpenEoProcessGraph,
    *,
    title: str = "geotwin-job",
    settings: OpenEoSettings | None = None,
) -> OpenEoJob:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    token = await get_access_token(cfg)
    headers = _auth_headers(token, cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        try:
            response = await client.post(
                "/jobs",
                json={
                    "process": process_graph.to_payload(),
                    "title": title,
                },
                headers=headers,
            )
            raise_for_response(response, source_name=SOURCE_NAME)
            payload = parse_json_response(response, source_name=SOURCE_NAME)
        except SourceOperationError as exc:
            _raise_auth_hint(exc)
            raise

        job_id = _job_id_from_create_response(response, payload)
        if not job_id:
            raise SourceOperationError("openEO job response did not include job id")

        # Creating a job leaves it idle until /results is posted (openEO API 1.0).
        try:
            await _start_batch_job(client, job_id, headers=headers)
        except SourceOperationError as exc:
            _raise_auth_hint(exc)
            raise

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
        try:
            payload = await get_json(
                client,
                f"/jobs/{job_id}",
                source_name=SOURCE_NAME,
                headers=_auth_headers(token, cfg),
            )
        except SourceOperationError as exc:
            _raise_auth_hint(exc)
            raise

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
            headers=_auth_headers(token, cfg),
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
            headers=_auth_headers(token, cfg),
        )

    raw = payload if isinstance(payload, dict) else {}
    return OpenEoJobResult(
        job_id=job_id,
        assets=_parse_assets(raw),
        raw=raw,
    )


def _is_presigned_asset_url(url: str) -> bool:
    """True when the asset URL is already authenticated (e.g. S3 pre-signed).

    Sending an openEO ``Authorization`` header to these URLs makes the CDSE
    object store reject the request with ``Invalid authorization header``.
    """
    lowered = url.lower()
    return any(
        marker in lowered
        for marker in (
            "x-amz-signature=",
            "x-amz-algorithm=",
            "x-amz-credential=",
            "x-amz-security-token=",
        )
    )


async def download_job_asset(
    url: str,
    *,
    settings: OpenEoSettings | None = None,
) -> bytes:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)

    # Pre-signed result URLs carry their own auth; openEO API-relative asset
    # links still need the OIDC bearer token.
    headers: dict[str, str] = {}
    if not _is_presigned_asset_url(url):
        token = await get_access_token(cfg)
        headers = _auth_headers(token, cfg)

    # GeoTIFF composites can be large; allow a longer download window.
    timeout = max(float(cfg.timeout), 300.0)
    async with create_http_client(timeout=timeout) as client:
        response = await client.get(url, headers=headers)
        if response.status_code >= 400:
            raise SourceOperationError(
                f"openEO asset download failed ({response.status_code}): {response.text[:200]}",
            )
        return response.content


async def list_jobs(
    *,
    settings: OpenEoSettings | None = None,
    limit: int = 50,
) -> list[OpenEoJob]:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)
    token = await get_access_token(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await get_json(
            client,
            "/jobs",
            source_name=SOURCE_NAME,
            params={"limit": limit},
            headers=_auth_headers(token, cfg),
        )

    jobs: list[OpenEoJob] = []
    raw_jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(raw_jobs, list):
        return jobs
    for item in raw_jobs:
        if not isinstance(item, dict):
            continue
        job_id = str(item.get("id") or item.get("job_id") or "")
        if not job_id:
            continue
        jobs.append(_parse_job(job_id, item))
    return jobs


async def poll_job_until_done(
    job_id: str,
    *,
    interval: float = 30.0,
    timeout: float = 3600.0,
    settings: OpenEoSettings | None = None,
) -> OpenEoJob:
    cfg = settings or get_openeo_settings()
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        job = await get_job(job_id, settings=cfg)
        if job.is_terminal:
            if not job.is_success:
                detail = f"openEO job {job_id} finished with status {job.status}"
                title = job.raw.get("title") if isinstance(job.raw, dict) else None
                if title:
                    detail = f"{detail} ({title})"
                token = await get_access_token(cfg)
                async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
                    messages = await _fetch_job_log_messages(
                        client,
                        job_id,
                        headers=_auth_headers(token, cfg),
                    )
                if messages:
                    detail = f"{detail}; logs: {' | '.join(messages)}"
                raise SourceOperationError(detail, status_code=None, retryable=False)
            return job
        if asyncio.get_running_loop().time() >= deadline:
            raise SourceOperationError(f"openEO job {job_id} timed out after {timeout}s")
        await asyncio.sleep(interval)


async def ping_openeo(settings: OpenEoSettings | None = None) -> None:
    cfg = settings or get_openeo_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        await get_json(client, "/", source_name=SOURCE_NAME)
