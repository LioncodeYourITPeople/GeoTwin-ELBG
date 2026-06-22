"""Public read-only open data endpoints (no authentication)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from broker.exceptions import BrokerError
from broker.fastapi import broker_http_exception
from broker.historization import list_recent_observations
from broker.schemas import EntityQuery
from broker.service import broker_is_configured, query_entities
from db.raster_layers import list_raster_layers

from app.dependencies.database import get_async_session
from app.routers.layers import RasterLayerListResponse, _serialize_layer
from app.routers.ogc import (
    list_ogc_layers,
    proxy_wfs_getfeature,
    proxy_wms_capabilities,
    proxy_wms_getmap,
)

router = APIRouter(prefix="/open", tags=["open-data"])


def _require_broker() -> None:
    if not broker_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scorpio broker integration is disabled",
        )


@router.get("/ngsi-ld/entities")
async def list_open_entities(
    type: str | None = None,
    id: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
) -> list[dict[str, Any]]:
    """Public NGSI-LD entity query (proxied to Scorpio)."""
    _require_broker()
    query = EntityQuery(type=type, id=id, limit=limit, offset=offset)
    try:
        return await query_entities(query)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc


@router.get("/ngsi-ld/history")
async def read_open_observation_history(
    entity_type: str | None = None,
    limit: int = Query(default=20, ge=1, le=200),
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    """Public observation history from TimescaleDB."""
    rows = await list_recent_observations(session, entity_type=entity_type, limit=limit)
    return {
        "items": [
            {
                "id": row.id,
                "entity_id": row.entity_id,
                "entity_type": row.entity_type,
                "observed_at": row.observed_at.isoformat(),
                "source": row.source,
                "created_at": row.created_at.isoformat(),
                "payload": row.payload,
            }
            for row in rows
        ],
        "total": len(rows),
    }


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


@router.get("/ogc/layers")
async def read_open_ogc_layers(
    group: str | None = None,
    pilot_region: str | None = None,
    service: str | None = None,
) -> dict[str, Any]:
    return await list_ogc_layers(group=group, pilot_region=pilot_region, service=service)


@router.get("/ogc/capabilities/wms")
async def read_open_wms_capabilities():
    return await proxy_wms_capabilities()


@router.get("/ogc/wms")
async def read_open_wms_proxy(
    layers: str = Query(...),
    bbox: str | None = None,
    width: int = 256,
    height: int = 256,
    transparent: bool = True,
):
    return await proxy_wms_getmap(
        layers=layers,
        bbox=bbox,
        width=width,
        height=height,
        transparent=transparent,
    )


@router.get("/ogc/wfs")
async def read_open_wfs_proxy(
    typenames: str = Query(...),
    cql_filter: str | None = None,
):
    return await proxy_wfs_getfeature(typenames=typenames, cql_filter=cql_filter)
