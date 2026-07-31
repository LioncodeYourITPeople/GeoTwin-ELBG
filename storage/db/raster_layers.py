"""Query and persist environmental raster layers."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from geoalchemy2.shape import from_shape
from shapely.geometry import box, mapping
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.raster_layers import EnvironmentalRasterLayer, EnvironmentalRasterTile


def bbox_to_polygon(west: float, south: float, east: float, north: float) -> Any:
    return from_shape(box(west, south, east, north), srid=4326)


def bbox_to_wgs84(
    bbox: tuple[float, float, float, float],
    *,
    crs: str,
) -> tuple[float, float, float, float]:
    """Reproject a ``(west, south, east, north)`` envelope to EPSG:4326.

    PostGIS ``bbox`` geometry and API ``stats.bbox`` are always WGS84 lon/lat so
    MapLibre and GeoJSON clients can consume them directly.
    """
    normalized = crs.strip().upper()
    if normalized in {"EPSG:4326", "4326"}:
        return bbox
    try:
        from rasterio.crs import CRS
        from rasterio.warp import transform_bounds
    except ImportError:  # pragma: no cover
        return bbox
    try:
        return transform_bounds(
            CRS.from_user_input(crs),
            CRS.from_epsg(4326),
            *bbox,
            densify_pts=21,
        )
    except Exception:  # noqa: BLE001 - leave coordinates unchanged if unprojectable
        return bbox


def layer_bbox_geojson(layer: EnvironmentalRasterLayer) -> dict[str, Any]:
    bounds = layer.stats.get("bbox")
    if isinstance(bounds, dict):
        west = float(bounds["west"])
        south = float(bounds["south"])
        east = float(bounds["east"])
        north = float(bounds["north"])
    else:
        west, south, east, north = 0.0, 0.0, 0.0, 0.0
    return mapping(box(west, south, east, north))


async def count_raster_layers(session: AsyncSession) -> int:
    query = select(func.count()).select_from(EnvironmentalRasterLayer)
    result = await session.execute(query)
    return int(result.scalar_one())


async def count_raster_layers_by_indicator(
    session: AsyncSession,
    *,
    pilot_region: str | None = None,
) -> dict[str, int]:
    query = (
        select(
            EnvironmentalRasterLayer.indicator,
            func.count(EnvironmentalRasterLayer.id),
        )
        .group_by(EnvironmentalRasterLayer.indicator)
        .order_by(EnvironmentalRasterLayer.indicator)
    )
    if pilot_region:
        query = query.where(EnvironmentalRasterLayer.pilot_region == pilot_region)
    result = await session.execute(query)
    return {indicator: count for indicator, count in result.all()}


async def count_raster_layers_by_pilot_region(session: AsyncSession) -> dict[str, int]:
    query = (
        select(
            EnvironmentalRasterLayer.pilot_region,
            func.count(EnvironmentalRasterLayer.id),
        )
        .group_by(EnvironmentalRasterLayer.pilot_region)
        .order_by(EnvironmentalRasterLayer.pilot_region)
    )
    result = await session.execute(query)
    return {region: count for region, count in result.all() if region}


async def list_raster_layers(
    session: AsyncSession,
    *,
    indicator: str | None = None,
    pilot_region: str | None = None,
    limit: int = 50,
) -> list[EnvironmentalRasterLayer]:
    query = select(EnvironmentalRasterLayer).order_by(EnvironmentalRasterLayer.observed_at.desc())
    if indicator:
        query = query.where(EnvironmentalRasterLayer.indicator == indicator)
    if pilot_region:
        query = query.where(EnvironmentalRasterLayer.pilot_region == pilot_region)
    query = query.limit(limit)
    result = await session.execute(query)
    return list(result.scalars().all())


async def get_raster_layer(
    session: AsyncSession,
    layer_id: int,
) -> EnvironmentalRasterLayer | None:
    result = await session.execute(
        select(EnvironmentalRasterLayer).where(EnvironmentalRasterLayer.id == layer_id),
    )
    return result.scalar_one_or_none()


async def _ensure_gdal_drivers(session: AsyncSession) -> None:
    """PostGIS ships with GDAL but disables drivers until explicitly enabled."""
    await session.execute(text("SET LOCAL postgis.gdal_enabled_drivers TO 'ENABLE_ALL'"))


async def create_raster_layer(
    session: AsyncSession,
    *,
    indicator: str,
    pilot_region: str,
    observed_at: datetime,
    composite_start: datetime,
    composite_end: datetime,
    storage_key: str,
    public_url: str | None,
    crs: str,
    bbox: tuple[float, float, float, float],
    stats: dict[str, Any],
    source_job_id: str | None,
    raster_bytes: bytes | None = None,
) -> EnvironmentalRasterLayer:
    west, south, east, north = bbox_to_wgs84(bbox, crs=crs)
    stats_with_bbox = {**stats, "bbox": {"west": west, "south": south, "east": east, "north": north}}
    layer = EnvironmentalRasterLayer(
        indicator=indicator,
        pilot_region=pilot_region,
        observed_at=observed_at,
        composite_start=composite_start,
        composite_end=composite_end,
        storage_key=storage_key,
        public_url=public_url,
        crs=crs,
        bbox=bbox_to_polygon(west, south, east, north),
        stats=stats_with_bbox,
        source_job_id=source_job_id,
    )
    session.add(layer)
    await session.flush()

    if raster_bytes:
        await _ensure_gdal_drivers(session)
        await session.execute(
            text(
                "INSERT INTO environmental_raster_tiles (layer_id, rast, note) "
                "VALUES (:layer_id, ST_FromGDALRaster(:data), :note)",
            ),
            {"layer_id": layer.id, "data": raster_bytes, "note": "overview"},
        )

    await session.commit()
    await session.refresh(layer)
    return layer
