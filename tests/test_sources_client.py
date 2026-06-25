"""Tests for shared HTTP client helpers."""

import httpx
import pytest

from sources.client import get_json, parse_json_response, raise_for_response
from sources.exceptions import SourceOperationError


def test_raise_for_response_detects_html_maintenance_page() -> None:
    response = httpx.Response(
        200,
        headers={"content-type": "text/html; charset=utf-8"},
        text=(
            "<!DOCTYPE html><html><head>"
            "<title>Server temporarily unavailable</title>"
            "</head><body>The server is temporarily unavailable</body></html>"
        ),
    )

    with pytest.raises(SourceOperationError, match="temporarily unavailable"):
        raise_for_response(response, source_name="Eurostat")

    with pytest.raises(SourceOperationError, match="Server temporarily unavailable"):
        parse_json_response(response, source_name="Eurostat")


@pytest.mark.asyncio
async def test_get_json_surfaces_html_maintenance_as_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        _ = request
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            text="<html><title>Server temporarily unavailable</title></html>",
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="https://example.com",
    ) as client:
        with pytest.raises(SourceOperationError, match="Eurostat is temporarily unavailable"):
            await get_json(client, "/data/demo", source_name="Eurostat")


@pytest.mark.asyncio
async def test_get_json_still_parses_valid_json() -> None:
    payload = {"value": {"0": 1.0}}

    def handler(request: httpx.Request) -> httpx.Response:
        _ = request
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="https://example.com",
    ) as client:
        result = await get_json(client, "/data/demo", source_name="Eurostat")
        assert result == payload
