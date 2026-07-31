"""Tests for COG → MapLibre raster tile rendering."""

from __future__ import annotations

from types import SimpleNamespace

import mercantile
import numpy as np
import pytest
import rasterio
from PIL import Image
from rasterio.crs import CRS
from rasterio.io import MemoryFile
from rasterio.transform import from_bounds
from rasterio.warp import transform_bounds

from map.raster_tiles import render_raster_tile_png
from map.styles import apply_colormap


def _utm_lst_cog_bytes(
    wgs_bbox: tuple[float, float, float, float],
    *,
    vmin: float = 285.0,
    vmax: float = 315.0,
    width: int = 64,
    height: int = 64,
) -> bytes:
    west, south, east, north = transform_bounds(
        CRS.from_epsg(4326),
        CRS.from_epsg(32635),
        *wgs_bbox,
    )
    cols = np.linspace(0.0, 1.0, width, dtype=np.float32)
    rows = np.linspace(0.0, 1.0, height, dtype=np.float32)
    xx, yy = np.meshgrid(cols, rows)
    data = (vmin + (vmax - vmin) * (0.35 * xx + 0.65 * yy)).astype(np.float32)
    transform = from_bounds(west, south, east, north, width, height)
    with MemoryFile() as memfile:
        with memfile.open(
            driver="GTiff",
            height=height,
            width=width,
            count=1,
            dtype="float32",
            crs="EPSG:32635",
            transform=transform,
        ) as dataset:
            dataset.write(data, 1)
        return memfile.read()


@pytest.mark.asyncio
async def test_render_lst_tile_uses_mercator_bounds_and_varies(monkeypatch: pytest.MonkeyPatch):
    wgs = (23.8, 41.1, 24.2, 41.4)
    cog = _utm_lst_cog_bytes(wgs)
    tile = mercantile.tile((wgs[0] + wgs[2]) / 2, (wgs[1] + wgs[3]) / 2, 11)

    async def fake_read(_key: str) -> bytes:
        return cog

    monkeypatch.setattr("map.raster_tiles._read_cog_bytes", fake_read)

    layer = SimpleNamespace(
        id=1,
        indicator="lst",
        storage_key="sentinel/nestos/lst/2024-01-01.tif",
        stats={"min": 285.0, "max": 315.0},
    )

    png = await render_raster_tile_png(layer, tile.z, tile.x, tile.y)
    image = Image.open(__import__("io").BytesIO(png)).convert("RGBA")
    arr = np.asarray(image)
    opaque = arr[..., 3] > 0
    assert opaque.mean() > 0.5

    opaque_rgb = arr[opaque][:, :3]
    assert len({tuple(pixel.tolist()) for pixel in opaque_rgb[::16]}) > 8

    outside = mercantile.tile(20.0, 45.0, 8)
    empty_png = await render_raster_tile_png(layer, outside.z, outside.x, outside.y)
    empty = np.asarray(Image.open(__import__("io").BytesIO(empty_png)).convert("RGBA"))
    assert (empty[..., 3] == 0).all()


def test_apply_colormap_stretch_uses_full_ramp():
    low = apply_colormap(
        np.array([[285.0]], dtype=np.float32),
        style="sentinel_lst",
        vmin=285.0,
        vmax=315.0,
    )[0, 0, :3]
    high = apply_colormap(
        np.array([[315.0]], dtype=np.float32),
        style="sentinel_lst",
        vmin=285.0,
        vmax=315.0,
    )[0, 0, :3]
    assert tuple(low.tolist()) != tuple(high.tolist())
