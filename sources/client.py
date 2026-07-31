"""Shared HTTP client helpers for external data sources."""

from __future__ import annotations

import re
from typing import Any

import httpx

from sources.config import get_http_retry_settings
from sources.exceptions import SourceNotFoundError, SourceOperationError
from sources.retry import with_retry

_HTML_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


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


def _is_html_content_type(content_type: str) -> bool:
    media_type = content_type.lower().split(";", maxsplit=1)[0].strip()
    return media_type in {"text/html", "application/xhtml+xml"} or media_type.endswith(
        "+html",
    )


def _html_page_summary(text: str) -> str:
    match = _HTML_TITLE_RE.search(text)
    if match:
        title = re.sub(r"\s+", " ", match.group(1)).strip()
        if title:
            return title
    lowered = text[:500].lower()
    if "temporarily unavailable" in lowered:
        return "Server temporarily unavailable"
    if "network error" in lowered:
        return "Network error"
    return "HTML error page"


def _raise_if_html_error_page(response: httpx.Response, *, source_name: str) -> None:
    text = response.text.strip()
    if not text:
        return

    content_type = response.headers.get("content-type", "")
    looks_like_html = text.lstrip().startswith(("<!DOCTYPE", "<!doctype", "<html", "<HTML"))
    if not _is_html_content_type(content_type) and not looks_like_html:
        return

    summary = _html_page_summary(text)
    raise SourceOperationError(
        f"{source_name} is temporarily unavailable ({response.status_code}): {summary}",
    )


def parse_json_response(response: httpx.Response, *, source_name: str) -> Any:
    if not response.content:
        return {}
    _raise_if_html_error_page(response, source_name=source_name)
    try:
        return response.json()
    except ValueError as exc:
        content_type = response.headers.get("content-type", "")
        snippet = response.text.strip()[:200]
        raise SourceOperationError(
            f"{source_name} returned non-JSON response ({response.status_code}, "
            f"content-type={content_type!r}): {snippet or '(empty body)'}",
        ) from exc


def _parse_retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if not raw:
        return None
    try:
        return float(raw.strip())
    except ValueError:
        return None


def raise_for_response(response: httpx.Response, *, source_name: str) -> None:
    if response.status_code == 404:
        raise SourceNotFoundError(
            f"{source_name} resource not found: {response_detail(response)}",
        )
    if response.status_code >= 400:
        raise SourceOperationError(
            f"{source_name} request failed ({response.status_code}): "
            f"{response_detail(response)}",
            status_code=response.status_code,
            retry_after=_parse_retry_after(response),
        )
    if response.is_success:
        _raise_if_html_error_page(response, source_name=source_name)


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
