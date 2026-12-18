"""Preset drift detection against Data Modeller API."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from sources.data_modeller.client import normalize_json_blob
from sources.data_modeller.config import GEOTWIN_DM_REFERENCE_NAMES, PRESETS_PATH
from sources.data_modeller.sync import build_preset_sync_report


@pytest.mark.asyncio
async def test_build_preset_sync_report_unreachable() -> None:
    with patch(
        "sources.data_modeller.sync.DataModellerClient.ping_live",
        new=AsyncMock(return_value=False),
    ):
        configured, reachable, statuses = await build_preset_sync_report()
    assert configured
    assert not reachable
    assert len(statuses) == len(GEOTWIN_DM_REFERENCE_NAMES)
    assert all(item.status == "unreachable" for item in statuses)


@pytest.mark.asyncio
async def test_build_preset_sync_report_in_sync() -> None:
    presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
    by_ref = {p["referenceName"]: p for p in presets}
    remote_rows = {
        ref: [{"id": "uuid", "JSON": by_ref[ref]["JSON"]}]
        for ref in GEOTWIN_DM_REFERENCE_NAMES
    }

    with patch(
        "sources.data_modeller.sync.DataModellerClient.ping_live",
        new=AsyncMock(return_value=True),
    ), patch(
        "sources.data_modeller.sync.DataModellerClient.schemas_by_reference_name",
        new=AsyncMock(return_value=remote_rows),
    ):
        _configured, reachable, statuses = await build_preset_sync_report()

    assert reachable
    assert all(item.status == "in_sync" for item in statuses)


def test_normalize_json_blob_stable() -> None:
    payload = {"type": "array", "content": {"type": "object", "pm25": {"type": "number"}}}
    assert normalize_json_blob(payload) == normalize_json_blob(json.dumps(payload))