"""Optional smoke test against local EDC management stubs."""

from __future__ import annotations

import os

import httpx
import pytest

from sharing.edc.settings import clear_edc_settings_cache


@pytest.mark.integration
@pytest.mark.asyncio
async def test_edc_stub_health() -> None:
    if os.environ.get("EDC_INTEGRATION") != "1":
        pytest.skip("Set EDC_INTEGRATION=1 and run make edc.up")

    url = os.environ.get("EDC_MANAGEMENT_URL", "http://127.0.0.1:19181")
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.get(f"{url.rstrip('/')}/check/health")
    assert response.status_code == 200
    clear_edc_settings_cache()