"""Tests for Sentinel openEO raster validation."""

from __future__ import annotations

import numpy as np
import pytest

from pipelines.nodes.sentinel_openeo.transform_raster import validate_raster_bytes

rasterio = pytest.importorskip("rasterio")
from rasterio.io import MemoryFile


def _sample_raster_bytes(
    *,
    width: int = 16,
    height: int = 16,
    value: float = 0.55,
    bbox: tuple[float, float, float, float] = (24.55, 41.05, 24.85, 41.25),
) -> bytes:
    west, south, east, north = bbox
    profile = {
        "driver": "GTiff",
        "dtype": "float32",
        "count": 1,
        "width": width,
        "height": height,
        "crs": "EPSG:4326",
        "transform": rasterio.transform.from_bounds(west, south, east, north, width, height),
        "compress": "lzw",
        "tiled": False,
    }
    array = np.full((height, width), value, dtype="float32")
    with MemoryFile() as memfile:
        with memfile.open(**profile) as dataset:
            dataset.write(array, 1)
        return memfile.read()


def test_sample_raster_validates() -> None:
    data = _sample_raster_bytes(value=0.55)
    meta = validate_raster_bytes(
        data,
        indicator="ndvi",
        pilot_region="nestos",
        expected_bbox=(24.55, 41.05, 24.85, 41.25),
    )
    assert meta.valid is True
    assert meta.stats["mean"] == pytest.approx(0.55)
