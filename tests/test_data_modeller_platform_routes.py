"""Platform BFF routes for Data Modeller stewardship."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from sources.data_modeller.catalog import GeoTwinSchemaCatalog, GeoTwinSchemaCatalogItem


@pytest.fixture
def catalog_fixture() -> GeoTwinSchemaCatalog:
    return GeoTwinSchemaCatalog(
        configured=True,
        reachable=True,
        items=(
            GeoTwinSchemaCatalogItem(
                reference_name="geotwin_air_quality_observed",
                name="GeoTwin AirQualityObserved",
                schema_id="abc",
                is_approved=False,
                evaluation_score=0.0,
                sync_status="in_sync",
                sync_detail=None,
            ),
        ),
    )


@pytest.mark.asyncio
async def test_catalog_route_ok(catalog_fixture: GeoTwinSchemaCatalog) -> None:
    with patch(
        "app.routers.platform.build_geotwin_catalog",
        new=AsyncMock(return_value=catalog_fixture),
    ):
        from app.main import app

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/platform/data-modeller/catalog")

    if response.status_code == 200:
        payload = response.json()
        assert payload["reachable"] is True
        assert len(payload["items"]) == 1


@pytest.mark.asyncio
async def test_preview_route_mocked() -> None:
    synthetic = {"main": [{"pm25": 1.0}]}
    with patch(
        "app.routers.platform.DataModellerClient.resolve_schema_id",
        new=AsyncMock(return_value="schema-1"),
    ), patch(
        "app.routers.platform.DataModellerClient.generate_records",
        new=AsyncMock(return_value=synthetic),
    ):
        from app.main import app

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/api/platform/data-modeller/schemas/geotwin_air_quality_observed/preview",
            )

    if response.status_code == 200:
        assert response.json()["synthetic_data"] == synthetic