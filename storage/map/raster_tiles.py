"""COG raster tiles served as PNG for MapLibre."""

from __future__ import annotations

import io
from typing import Any

import mercantile
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.io import MemoryFile
from rasterio.transform import from_bounds
from rasterio.warp import reproject
from db.models.raster_layers import EnvironmentalRasterLayer
from files.service import get_object_stream
from map.styles import apply_colormap, style_for_indicator

TILE_SIZE = 256

# Class-code ramps must keep absolute values (no min/max stretch).
_CATEGORICAL_STYLES = frozenset({"landuse_corine", "admin_boundaries", "osm_roads"})


async def _read_cog_bytes(storage_key: str) -> bytes:
    _, chunks = await get_object_stream(storage_key)
    return b"".join([chunk async for chunk in chunks])


def _tile_mercator_transform(z: int, x: int, y: int):
    """Affine transform for an XYZ tile in EPSG:3857."""
    tile_bounds = mercantile.xy_bounds(x, y, z)
    return from_bounds(
        tile_bounds.left,
        tile_bounds.bottom,
        tile_bounds.right,
        tile_bounds.top,
        TILE_SIZE,
        TILE_SIZE,
    )


def _stretch_range(layer: EnvironmentalRasterLayer, style: str) -> tuple[float | None, float | None]:
    if style in _CATEGORICAL_STYLES:
        return None, None
    stats: dict[str, Any] = layer.stats if isinstance(layer.stats, dict) else {}
    vmin = stats.get("min")
    vmax = stats.get("max")
    if isinstance(vmin, (int, float)) and isinstance(vmax, (int, float)) and vmax > vmin:
        return float(vmin), float(vmax)
    return None, None


async def render_raster_tile_png(
    layer: EnvironmentalRasterLayer,
    z: int,
    x: int,
    y: int,
) -> bytes:
    if not layer.storage_key:
        raise ValueError(f"Raster layer {layer.id} has no storage_key")

    cog_bytes = await _read_cog_bytes(layer.storage_key)
    dst_transform = _tile_mercator_transform(z, x, y)
    dst_crs = "EPSG:3857"

    with MemoryFile(cog_bytes) as memfile:
        with memfile.open() as src:
            # NaN fill so uncovered pixels stay transparent (not NDVI-brown zeros).
            data = np.full((src.count, TILE_SIZE, TILE_SIZE), np.nan, dtype=np.float32)
            for band_index in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, band_index),
                    destination=data[band_index - 1],
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=dst_transform,
                    dst_crs=dst_crs,
                    resampling=Resampling.bilinear,
                    src_nodata=src.nodata,
                    dst_nodata=np.nan,
                )
            values = data[0]
            style = style_for_indicator(layer.indicator)
            vmin, vmax = _stretch_range(layer, style)
            rgba = apply_colormap(
                values,
                style=style,
                nodata=src.nodata,
                vmin=vmin,
                vmax=vmax,
            )

    from PIL import Image

    image = Image.fromarray(rgba, mode="RGBA")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
