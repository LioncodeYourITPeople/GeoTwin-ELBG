"""Public read-only open data endpoints (no authentication)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from broker.exceptions import BrokerError
from broker.fastapi import broker_http_exception
from broker.historization import list_recent_observations
from broker.schemas import EntityQuery
from broker.service import broker_is_configured, query_entities
from catalog.dcat import open_ngsi_entity_types
from catalog.ldes import (
    PREFIX_SENTINEL_STAC,
    LdesMember,
    build_event_stream,
    build_member_document,
    list_available_streams,
    members_from_garage_objects,
    members_from_raster_layers,
)
from db.raster_layers import get_raster_layer, list_raster_layers
from files.exceptions import FileStorageNotConfiguredError, FileStorageOperationError
from files.service import garage_is_configured, list_objects_by_prefix
from sharing.access import is_public_broker_entity, is_public_observation_entity

from app.dependencies.database import get_async_session
from app.routers.layers import RasterLayerListResponse, _serialize_layer
from app.routers.map import list_map_layers, read_raster_tile, read_vector_layer

router = APIRouter(prefix="/open", tags=["open-data"])


def _require_broker() -> None:
    if not broker_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scorpio broker integration is disabled",
        )


def _parse_after(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid after timestamp: {value}",
        ) from exc


@router.get("/ngsi-ld/entities")
async def list_open_entities(
    type: str | None = None,
    id: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
) -> list[dict[str, Any]]:
    """Public NGSI-LD entity query (proxied to Scorpio)."""
    _require_broker()
    if type is not None and type not in open_ngsi_entity_types():
        return []
    query = EntityQuery(type=type, id=id, limit=limit, offset=offset)
    try:
        entities = await query_entities(query)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
    filtered: list[dict[str, Any]] = [
        entity for entity in entities if is_public_broker_entity(entity)
    ]
    return filtered


@router.get("/ngsi-ld/history")
async def read_open_observation_history(
    entity_type: str | None = None,
    limit: int = Query(default=20, ge=1, le=200),
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    """Public observation history from TimescaleDB (open upstream sources only)."""
    if entity_type is not None and entity_type not in open_ngsi_entity_types():
        return {"items": [], "total": 0}
    rows = await list_recent_observations(session, entity_type=entity_type, limit=limit)
    items = []
    for row in rows:
        entity = row.payload if isinstance(row.payload, dict) else {}
        if is_public_observation_entity(entity, row.entity_type):
            items.append(
                {
                    "id": row.id,
                    "entity_id": row.entity_id,
                    "entity_type": row.entity_type,
                    "observed_at": row.observed_at.isoformat(),
                    "source": row.source,
                    "created_at": row.created_at.isoformat(),
                    "payload": row.payload,
                }
            )
    return {"items": items, "total": len(items)}


@router.get("/layers", response_model=RasterLayerListResponse)
async def read_open_layers(
    indicator: str | None = None,
    pilot_region: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_async_session),
) -> RasterLayerListResponse:
    """Public environmental raster layer catalog."""
    rows = await list_raster_layers(
        session,
        indicator=indicator,
        pilot_region=pilot_region,
        limit=limit,
    )
    return RasterLayerListResponse(items=[_serialize_layer(row) for row in rows])


@router.get("/ldes")
async def list_ldes_streams() -> dict[str, Any]:
    """Index of public Linked Data Event Streams."""
    return list_available_streams()


@router.get("/ldes/sentinel")
async def read_sentinel_stac_ldes(
    limit: int = Query(default=50, ge=1, le=200),
    after: str | None = Query(
        default=None,
        description="ISO-8601 lower bound on dct:created (exclusive)",
    ),
) -> dict[str, Any]:
    """LDES view over Garage Sentinel STAC sidecars."""
    after_dt = _parse_after(after)
    members: list[LdesMember] = []
    if garage_is_configured():
        try:
            objects = await list_objects_by_prefix(PREFIX_SENTINEL_STAC, limit=limit)
            members = members_from_garage_objects(objects)
        except (FileStorageNotConfiguredError, FileStorageOperationError):
            members = []
    return build_event_stream(
        "sentinel",
        title="GeoTwin Sentinel STAC Event Stream",
        description=(
            "Temporal Linked Data Event Stream of Copernicus Data Space STAC "
            "catalog sidecars stored under pipelines/sentinel."
        ),
        dataset_id="geotwin-sentinel-stac",
        members=members[:limit],
        after=after_dt,
    )


@router.get("/ldes/sentinel/nodes/{member_id}")
async def read_sentinel_stac_ldes_node(member_id: str) -> dict[str, Any]:
    """Single TREE member for a Sentinel STAC sidecar."""
    if not garage_is_configured():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"LDES member not found: {member_id}",
        )
    try:
        objects = await list_objects_by_prefix(PREFIX_SENTINEL_STAC, limit=500)
    except (FileStorageNotConfiguredError, FileStorageOperationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    members = members_from_garage_objects(objects)
    match = next((m for m in members if m.member_id == member_id), None)
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"LDES member not found: {member_id}",
        )
    return build_member_document("sentinel", match)


@router.get("/ldes/indicators")
async def read_indicator_ldes(
    indicator: str | None = None,
    pilot_region: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    after: str | None = Query(
        default=None,
        description="ISO-8601 lower bound on dct:created (exclusive)",
    ),
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    """LDES view over PostGIS environmental indicator rasters."""
    after_dt = _parse_after(after)
    rows = await list_raster_layers(
        session,
        indicator=indicator,
        pilot_region=pilot_region,
        limit=limit,
    )
    members = members_from_raster_layers(rows)
    return build_event_stream(
        "indicators",
        title="GeoTwin Sentinel Indicator Event Stream",
        description=(
            "Temporal Linked Data Event Stream of openEO Sentinel indicator "
            "rasters (NDVI, NO₂, aerosol, LST) catalogued in PostGIS."
        ),
        dataset_id="geotwin-sentinel-indicators",
        members=members,
        after=after_dt,
    )


@router.get("/ldes/indicators/nodes/{member_id}")
async def read_indicator_ldes_node(
    member_id: str,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    """Single TREE member for an indicator raster layer."""
    if not member_id.startswith("indicator-"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"LDES member not found: {member_id}",
        )
    try:
        layer_id = int(member_id.removeprefix("indicator-"))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"LDES member not found: {member_id}",
        ) from exc
    layer = await get_raster_layer(session, layer_id)
    if layer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"LDES member not found: {member_id}",
        )
    members = members_from_raster_layers([layer])
    return build_member_document("indicators", members[0])


@router.get("/map/layers")
async def read_open_map_layers(
    group: str | None = None,
    pilot_region: str | None = None,
    kind: str | None = None,
) -> dict[str, Any]:
    return await list_map_layers(group=group, pilot_region=pilot_region, kind=kind)


@router.get("/map/vectors/{layer_id}")
async def read_open_vector_layer(
    layer_id: str,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    return await read_vector_layer(layer_id, session=session)


@router.get("/map/raster/{layer_id}/tiles/{z}/{x}/{y}.png")
async def read_open_raster_tile(
    layer_id: int,
    z: int,
    x: int,
    y: int,
    session: AsyncSession = Depends(get_async_session),
):
    return await read_raster_tile(layer_id, z, x, y, session=session)
