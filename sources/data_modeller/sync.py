"""Compare repo presets with Data Modeller schema rows."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from sources.data_modeller.client import DataModellerClient, normalize_json_blob
from sources.data_modeller.config import GEOTWIN_DM_REFERENCE_NAMES, PRESETS_PATH
from sources.exceptions import SourceNotConfiguredError, SourceOperationError

PresetDriftStatus = Literal["in_sync", "missing", "drift", "unreachable"]


@dataclass(frozen=True, slots=True)
class PresetSyncStatus:
    reference_name: str
    status: PresetDriftStatus
    detail: str | None = None


def load_local_presets() -> list[dict[str, Any]]:
    return json.loads(PRESETS_PATH.read_text(encoding="utf-8"))


def local_preset_by_reference() -> dict[str, dict[str, Any]]:
    return {str(p["referenceName"]): p for p in load_local_presets()}


async def build_preset_sync_report() -> tuple[bool, bool, list[PresetSyncStatus]]:
    """
    Returns (configured, reachable, preset statuses).
    reachable is False when the API health check fails.
    """
    try:
        client = DataModellerClient()
    except SourceNotConfiguredError:
        statuses = [
            PresetSyncStatus(
                reference_name=ref,
                status="unreachable",
                detail="Data Modeller credentials not configured",
            )
            for ref in GEOTWIN_DM_REFERENCE_NAMES
        ]
        return False, False, statuses

    configured = True
    if not await client.ping_live():
        statuses = [
            PresetSyncStatus(
                reference_name=ref,
                status="unreachable",
                detail="Data Modeller API is not reachable",
            )
            for ref in GEOTWIN_DM_REFERENCE_NAMES
        ]
        return configured, False, statuses

    local = local_preset_by_reference()
    try:
        by_ref = await client.schemas_by_reference_name()
    except SourceOperationError as exc:
        statuses = [
            PresetSyncStatus(
                reference_name=ref,
                status="unreachable",
                detail=str(exc),
            )
            for ref in GEOTWIN_DM_REFERENCE_NAMES
        ]
        return configured, True, statuses

    results: list[PresetSyncStatus] = []
    for ref in GEOTWIN_DM_REFERENCE_NAMES:
        preset = local.get(ref)
        if preset is None:
            results.append(
                PresetSyncStatus(
                    reference_name=ref,
                    status="drift",
                    detail="Missing from geotwin-schemas.json",
                ),
            )
            continue
        desired = normalize_json_blob(preset["JSON"])
        rows = by_ref.get(ref, [])
        if not rows:
            results.append(
                PresetSyncStatus(
                    reference_name=ref,
                    status="missing",
                    detail="Not seeded in Data Modeller (run make data-modeller.seed)",
                ),
            )
            continue
        matched = False
        for row in rows:
            current = row.get("JSON")
            if current is not None and normalize_json_blob(current) == desired:
                matched = True
                break
        if matched:
            results.append(PresetSyncStatus(reference_name=ref, status="in_sync"))
        else:
            results.append(
                PresetSyncStatus(
                    reference_name=ref,
                    status="drift",
                    detail="Synth JSON differs from repo preset (regenerate and seed)",
                ),
            )
    return configured, True, results