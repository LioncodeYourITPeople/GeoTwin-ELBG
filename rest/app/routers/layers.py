"""Environmental raster layer catalog API."""

import math
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from db.raster_layers import get_raster_layer, layer_bbox_geojson, list_raster_layers

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAuthenticated

router = APIRouter(prefix="/layers", tags=["layers"])


class RasterLayerItem(BaseModel):
    id: int
    indicator: str
    pilot_region: str
    observed_at: str
    composite_start: str
    composite_end: str
    storage_key: str
    public_url: str | None
    crs: str
    stats: dict[str, Any]
    source_job_id: str | None
    created_at: str


class RasterLayerListResponse(BaseModel):
    items: list[RasterLayerItem]


class RasterLayerBBoxResponse(BaseModel):
    id: int
    type: str = "Feature"
    geometry: dict[str, Any]
    properties: dict[str, Any]


def _json_safe_value(value: Any) -> Any:
    """Replace NaN/Inf floats so responses are valid RFC 8259 JSON."""
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(value, dict):
        return {key: _json_safe_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe_value(item) for item in value]
    return value


def _serialize_layer(layer: Any) -> RasterLayerItem:
    return RasterLayerItem(
        id=layer.id,
        indicator=layer.indicator,
        pilot_region=layer.pilot_region,
        observed_at=layer.observed_at.isoformat(),
        composite_start=layer.composite_start.isoformat(),
        composite_end=layer.composite_end.isoformat(),
        storage_key=layer.storage_key,
        public_url=layer.public_url,
        crs=layer.crs,
        stats=_json_safe_value(layer.stats or {}),
        source_job_id=layer.source_job_id,
        created_at=layer.created_at.isoformat(),
    )


@router.get("", response_model=RasterLayerListResponse)
async def read_layers(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    indicator: str | None = None,
    pilot_region: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_async_session),
) -> RasterLayerListResponse:
    rows = await list_raster_layers(
        session,
        indicator=indicator,
        pilot_region=pilot_region,
        limit=limit,
    )
    return RasterLayerListResponse(items=[_serialize_layer(row) for row in rows])


@router.get("/{layer_id}", response_model=RasterLayerItem)
async def read_layer(
    layer_id: int,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> RasterLayerItem:
    layer = await get_raster_layer(session, layer_id)
    if layer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Layer not found")
    return _serialize_layer(layer)


@router.get("/{layer_id}/bbox", response_model=RasterLayerBBoxResponse)
async def read_layer_bbox(
    layer_id: int,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> RasterLayerBBoxResponse:
    layer = await get_raster_layer(session, layer_id)
    if layer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Layer not found")
    return RasterLayerBBoxResponse(
        id=layer.id,
        geometry=layer_bbox_geojson(layer),
        properties={
            "indicator": layer.indicator,
            "pilotRegion": layer.pilot_region,
            "publicUrl": layer.public_url,
        },
    )
