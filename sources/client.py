"""Shared HTTP client helpers for external data sources."""

from __future__ import annotations

from typing import Any

import httpx

from sources.config import get_http_retry_settings
from sources.exceptions import SourceNotFoundError, SourceOperationError
from sources.retry import with_retry


def create_http_client(
    *,
    base_url: str | None = None,
    timeout: float = 30.0,
    headers: dict[str, str] | None = None,
) -> httpx.AsyncClient:
    kwargs: dict[str, Any] = {
        "timeout": timeout,
        "headers": headers or {},
        "follow_redirects": True,
    }
    if base_url:
        kwargs["base_url"] = base_url.rstrip("/")
    return httpx.AsyncClient(**kwargs)


def response_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            for key in ("detail", "message", "error", "title", "description"):
                value = payload.get(key)
                if value:
                    return str(value)
            if payload.get("success") is False:
                error = payload.get("error")
                if isinstance(error, dict):
                    return str(error.get("message") or error)
    except ValueError:
        pass
    text = response.text.strip()
    return text or f"HTTP {response.status_code}"


def parse_json_response(response: httpx.Response, *, source_name: str) -> Any:
    if not response.content:
        return {}
    try:
        return response.json()
    except ValueError as exc:
        content_type = response.headers.get("content-type", "")
        snippet = response.text.strip()[:200]
        raise SourceOperationError(
            f"{source_name} returned non-JSON response ({response.status_code}, "
            f"content-type={content_type!r}): {snippet or '(empty body)'}",
        ) from exc


def raise_for_response(response: httpx.Response, *, source_name: str) -> None:
    if response.status_code == 404:
        raise SourceNotFoundError(
            f"{source_name} resource not found: {response_detail(response)}",
        )
    if response.status_code >= 400:
        raise SourceOperationError(
            f"{source_name} request failed ({response.status_code}): "
            f"{response_detail(response)}",
        )


async def get_json(
    client: httpx.AsyncClient,
    path: str,
    *,
    source_name: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    retry = get_http_retry_settings()

    async def _request() -> Any:
        response = await client.get(path, params=params, headers=headers)
        raise_for_response(response, source_name=source_name)
        return parse_json_response(response, source_name=source_name)

    return await with_retry(
        _request,
        max_attempts=retry.max_attempts,
        base_delay=retry.base_delay,
        max_delay=retry.max_delay,
    )


async def post_json(
    client: httpx.AsyncClient,
    path: str,
    *,
    source_name: str,
    json: dict[str, Any] | None = None,
    data: dict[str, Any] | str | None = None,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    retry = get_http_retry_settings()

    async def _request() -> Any:
        response = await client.post(
            path,
            json=json,
            data=data,
            params=params,
            headers=headers,
        )
        raise_for_response(response, source_name=source_name)
        return parse_json_response(response, source_name=source_name)

    return await with_retry(
        _request,
        max_attempts=retry.max_attempts,
        base_delay=retry.base_delay,
        max_delay=retry.max_delay,
    )
