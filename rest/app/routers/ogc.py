"""OGC WMS/WFS registry and capabilities proxy."""

from __future__ import annotations

from typing import Annotated, Any

import httpx
from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import Response

from catalog.ogc import (
    get_ogc_settings,
    layer_to_dict,
    load_ogc_registry,
)

router = APIRouter(prefix="/ogc", tags=["ogc"])


def _geoserver_base() -> str:
    return get_ogc_settings().geoserver_url.rstrip("/")


@router.get("/layers")
async def list_ogc_layers(
    group: str | None = None,
    pilot_region: str | None = None,
    service: str | None = None,
) -> dict[str, Any]:
    registry = load_ogc_registry()
    layers = registry.layers
    if group:
        layers = [layer for layer in layers if layer.group == group]
    if pilot_region:
        layers = [
            layer
            for layer in layers
            if layer.pilot_region is None or layer.pilot_region == pilot_region
        ]
    if service:
        layers = [layer for layer in layers if layer.service == service]
    return {
        "workspace": registry.workspace,
        "wms_path": registry.wms_path,
        "wfs_path": registry.wfs_path,
        "layer_groups": [group.model_dump() for group in registry.layer_groups],
        "items": [layer_to_dict(layer) for layer in layers],
        "total": len(layers),
    }


@router.get("/capabilities/wms")
async def proxy_wms_capabilities() -> Response:
    registry = load_ogc_registry()
    url = f"{_geoserver_base()}{registry.wms_path}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                url,
                params={"SERVICE": "WMS", "REQUEST": "GetCapabilities", "VERSION": "1.3.0"},
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"GeoServer unavailable: {exc}",
        ) from exc
    return Response(content=response.content, media_type=response.headers.get("content-type"))


@router.get("/wms")
async def proxy_wms_getmap(
    layers: Annotated[str, Query(description="Qualified layer name, e.g. geotwin:nestos_landuse")],
    bbox: str | None = None,
    width: int = 256,
    height: int = 256,
    transparent: bool = True,
) -> Response:
    registry = load_ogc_registry()
    params: dict[str, str | int | bool] = {
        "SERVICE": "WMS",
        "VERSION": "1.3.0",
        "REQUEST": "GetMap",
        "LAYERS": layers,
        "CRS": "EPSG:3857",
        "WIDTH": width,
        "HEIGHT": height,
        "FORMAT": "image/png",
        "TRANSPARENT": str(transparent).lower(),
    }
    if bbox:
        params["BBOX"] = bbox
    url = f"{_geoserver_base()}{registry.wms_path}"
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"GeoServer WMS error: {exc}",
        ) from exc
    return Response(
        content=response.content,
        media_type=response.headers.get("content-type", "image/png"),
    )


@router.get("/wfs")
async def proxy_wfs_getfeature(
    typenames: str,
    cql_filter: str | None = None,
) -> Response:
    registry = load_ogc_registry()
    params: dict[str, str] = {
        "SERVICE": "WFS",
        "VERSION": "2.0.0",
        "REQUEST": "GetFeature",
        "TYPENAMES": typenames,
        "OUTPUTFORMAT": "application/json",
        "SRSNAME": "EPSG:4326",
    }
    if cql_filter:
        params["CQL_FILTER"] = cql_filter
    url = f"{_geoserver_base()}{registry.wfs_path}"
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"GeoServer WFS error: {exc}",
        ) from exc
    return Response(
        content=response.content,
        media_type=response.headers.get("content-type", "application/json"),
    )
