"""COG raster tiles served as PNG for MapLibre."""

from __future__ import annotations

import io

import mercantile
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.io import MemoryFile
from rasterio.warp import calculate_default_transform, reproject
from sqlalchemy.ext.asyncio import AsyncSession

from db.raster_layers import get_raster_layer
from files.service import get_object_stream
from map.styles import apply_colormap

TILE_SIZE = 256


async def _read_cog_bytes(storage_key: str) -> bytes:
    _, chunks = await get_object_stream(storage_key)
    return b"".join([chunk async for chunk in chunks])


async def render_raster_tile_png(
    session: AsyncSession,
    layer_id: int,
    z: int,
    x: int,
    y: int,
) -> bytes:
    layer = await get_raster_layer(session, layer_id)
    if layer is None:
        raise KeyError(f"Raster layer not found: {layer_id}")
    if not layer.storage_key:
        raise ValueError(f"Raster layer {layer_id} has no storage_key")

    cog_bytes = await _read_cog_bytes(layer.storage_key)
    tile_bounds = mercantile.bounds(x, y, z)

    with MemoryFile(cog_bytes) as memfile:
        with memfile.open() as src:
            dst_crs = "EPSG:3857"
            dst_transform, _, _ = calculate_default_transform(
                src.crs,
                dst_crs,
                TILE_SIZE,
                TILE_SIZE,
                left=tile_bounds.west,
                bottom=tile_bounds.south,
                right=tile_bounds.east,
                top=tile_bounds.north,
            )
            data = np.empty((src.count, TILE_SIZE, TILE_SIZE), dtype=np.float32)
            for band_index in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, band_index),
                    destination=data[band_index - 1],
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=dst_transform,
                    dst_crs=dst_crs,
                    resampling=Resampling.bilinear,
                )
            values = data[0]
            style = f"sentinel_{layer.indicator}"
            rgba = apply_colormap(values, style=style, nodata=src.nodata)

    from PIL import Image

    image = Image.fromarray(rgba, mode="RGBA")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
