"""GeoTwin preset catalog merged with Tool 9 schema metadata."""

from __future__ import annotations

from dataclasses import dataclass

from sources.data_modeller.client import DataModellerClient
from sources.data_modeller.config import GEOTWIN_DM_REFERENCE_NAMES
from sources.data_modeller.sync import (
    PresetSyncStatus,
    build_preset_sync_report,
    local_preset_by_reference,
)
from sources.exceptions import SourceNotConfiguredError, SourceOperationError


@dataclass(frozen=True, slots=True)
class GeoTwinSchemaCatalogItem:
    reference_name: str
    name: str
    schema_id: str | None
    is_approved: bool | None
    evaluation_score: float | None
    sync_status: str
    sync_detail: str | None


@dataclass(frozen=True, slots=True)
class GeoTwinSchemaCatalog:
    configured: bool
    reachable: bool
    items: tuple[GeoTwinSchemaCatalogItem, ...]


def _sync_map(
    statuses: list[PresetSyncStatus],
) -> dict[str, PresetSyncStatus]:
    return {row.reference_name: row for row in statuses}


def _score(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def build_geotwin_catalog() -> GeoTwinSchemaCatalog:
    configured, reachable, sync_statuses = await build_preset_sync_report()
    sync_by_ref = _sync_map(sync_statuses)
    local = local_preset_by_reference()

    if not configured:
        return GeoTwinSchemaCatalog(configured=False, reachable=False, items=())

    if not reachable:
        items = tuple(
            GeoTwinSchemaCatalogItem(
                reference_name=ref,
                name=str(local.get(ref, {}).get("name", ref)),
                schema_id=None,
                is_approved=None,
                evaluation_score=None,
                sync_status=sync_by_ref.get(ref, PresetSyncStatus(ref, "unreachable")).status,
                sync_detail=sync_by_ref.get(ref, PresetSyncStatus(ref, "unreachable")).detail,
            )
            for ref in GEOTWIN_DM_REFERENCE_NAMES
        )
        return GeoTwinSchemaCatalog(configured=True, reachable=False, items=items)

    try:
        client = DataModellerClient()
        token = await client.fetch_access_token()
        by_ref = await client.schemas_by_reference_name(token=token)
    except (SourceNotConfiguredError, SourceOperationError):
        items = tuple(
            GeoTwinSchemaCatalogItem(
                reference_name=ref,
                name=str(local.get(ref, {}).get("name", ref)),
                schema_id=None,
                is_approved=None,
                evaluation_score=None,
                sync_status=sync_by_ref.get(ref, PresetSyncStatus(ref, "unreachable")).status,
                sync_detail=sync_by_ref.get(ref, PresetSyncStatus(ref, "unreachable")).detail,
            )
            for ref in GEOTWIN_DM_REFERENCE_NAMES
        )
        return GeoTwinSchemaCatalog(configured=True, reachable=False, items=items)

    catalog_items: list[GeoTwinSchemaCatalogItem] = []
    for ref in GEOTWIN_DM_REFERENCE_NAMES:
        preset = local.get(ref, {})
        sync_row = sync_by_ref.get(ref, PresetSyncStatus(ref, "missing"))
        row = None
        for candidate in by_ref.get(ref, []):
            if candidate.get("id"):
                row = candidate
                break
        schema_id = str(row["id"]) if row and row.get("id") else None
        display_name = (
            str(row.get("name"))
            if row and row.get("name")
            else str(preset.get("name", ref))
        )
        approved_raw = row.get("isApproved") if row else None
        is_approved = bool(approved_raw) if approved_raw is not None else None
        catalog_items.append(
            GeoTwinSchemaCatalogItem(
                reference_name=ref,
                name=display_name,
                schema_id=schema_id,
                is_approved=is_approved,
                evaluation_score=_score(row.get("evaluationScore") if row else None),
                sync_status=sync_row.status,
                sync_detail=sync_row.detail,
            ),
        )

    return GeoTwinSchemaCatalog(
        configured=True,
        reachable=True,
        items=tuple(catalog_items),
    )