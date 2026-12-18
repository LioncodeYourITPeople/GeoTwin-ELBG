"""GeoTwin Data Modeller catalog builder."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from sources.data_modeller.catalog import build_geotwin_catalog
from sources.data_modeller.config import GEOTWIN_DM_REFERENCE_NAMES
from sources.data_modeller.sync import PresetSyncStatus


@pytest.mark.asyncio
async def test_build_geotwin_catalog_merges_dm_rows() -> None:
    sync = [PresetSyncStatus(ref, "in_sync") for ref in GEOTWIN_DM_REFERENCE_NAMES]
    by_ref = {
        ref: [
            {
                "id": f"id-{ref}",
                "name": f"Name {ref}",
                "referenceName": ref,
                "isApproved": False,
                "evaluationScore": 0,
            },
        ]
        for ref in GEOTWIN_DM_REFERENCE_NAMES
    }

    with patch(
        "sources.data_modeller.catalog.build_preset_sync_report",
        new=AsyncMock(return_value=(True, True, sync)),
    ), patch(
        "sources.data_modeller.catalog.DataModellerClient.fetch_access_token",
        new=AsyncMock(return_value="token"),
    ), patch(
        "sources.data_modeller.catalog.DataModellerClient.schemas_by_reference_name",
        new=AsyncMock(return_value=by_ref),
    ):
        catalog = await build_geotwin_catalog()

    assert catalog.configured and catalog.reachable
    assert len(catalog.items) == 3
    assert catalog.items[0].schema_id == f"id-{GEOTWIN_DM_REFERENCE_NAMES[0]}"
    assert catalog.items[0].sync_status == "in_sync"
    assert catalog.items[0].is_approved is False