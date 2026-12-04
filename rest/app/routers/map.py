"""Native map layer API (PostGIS GeoJSON and COG raster tiles)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from catalog.map_layers import layer_to_dict, load_map_registry
from db.raster_layers import get_raster_layer
from map.vectors import fetch_vector_geojson
from map.raster_tiles import render_raster_tile_png

from app.dependencies.database import get_async_session

router = APIRouter(prefix="/map", tags=["map"])


def _published_layers(layers: list) -> list:
    """Hide VuLens until a cluster file exists."""
    from ml.vulens.paths import clusters_path

    if clusters_path().is_file():
        return layers
    return [layer for layer in layers if layer.id != "vulens_clusters"]


async def list_map_layers(
    group: str | None = None,
    pilot_region: str | None = None,
    kind: str | None = None,
) -> dict[str, Any]:
    registry = load_map_registry()
    layers = _published_layers(registry.layers)
    if group:
        layers = [layer for layer in layers if layer.group == group]
    if pilot_region:
        layers = [
            layer
            for layer in layers
            if layer.pilot_region is None or layer.pilot_region == pilot_region
        ]
    if kind:
        layers = [layer for layer in layers if layer.kind == kind]
    from ml.vulens.paths import clusters_path

    hidden = set() if clusters_path().is_file() else {"vulens_clusters"}
    groups = []
    for layer_group in registry.layer_groups:
        dumped = layer_group.model_dump()
        dumped["layers"] = [layer_id for layer_id in dumped["layers"] if layer_id not in hidden]
        groups.append(dumped)
    return {
        "layer_groups": groups,
        "items": [layer_to_dict(layer) for layer in layers],
        "total": len(layers),
    }


@router.get("/layers")
async def read_map_layers(
    group: str | None = None,
    pilot_region: str | None = None,
    kind: str | None = None,
) -> dict[str, Any]:
    return await list_map_layers(group=group, pilot_region=pilot_region, kind=kind)


@router.get("/vectors/{layer_id}")
async def read_vector_layer(
    layer_id: str,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    try:
        return await fetch_vector_geojson(session, layer_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/raster/{layer_id}/tiles/{z}/{x}/{y}.png")
async def read_raster_tile(
    layer_id: int,
    z: int,
    x: int,
    y: int,
    session: AsyncSession = Depends(get_async_session),
) -> Response:
    if z < 0 or x < 0 or y < 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid tile coordinates")
    try:
        layer = await get_raster_layer(session, layer_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Raster tile unavailable: {exc}",
        ) from exc
    if layer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Raster layer not found: {layer_id}",
        )
    try:
        png = await render_raster_tile_png(layer, z, x, y)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Raster tile unavailable: {exc}",
        ) from exc
    return Response(
        content=png,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=300"},
    )
