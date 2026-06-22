"""Raster validation and metadata extraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

try:
    import rasterio
    from rasterio.io import MemoryFile
except ImportError:  # pragma: no cover - optional in minimal envs
    rasterio = None  # type: ignore[assignment]
    MemoryFile = None  # type: ignore[assignment,misc]


@dataclass(frozen=True)
class RasterMetadata:
    indicator: str
    pilot_region: str
    crs: str
    bbox: tuple[float, float, float, float]
    stats: dict[str, Any]
    valid: bool
    errors: list[str]


def _value_range_ok(indicator: str, min_value: float, max_value: float) -> bool:
    if indicator == "ndvi":
        return min_value >= -1.5 and max_value <= 1.5
    if indicator == "lst":
        return min_value >= 200 and max_value <= 400
    if indicator in {"no2", "aerosol"}:
        return min_value >= 0
    return True


def validate_raster_bytes(
    data: bytes,
    *,
    indicator: str,
    pilot_region: str,
    expected_bbox: tuple[float, float, float, float] | None = None,
    max_nodata_ratio: float = 0.85,
) -> RasterMetadata:
    errors: list[str] = []
    if rasterio is None or MemoryFile is None:
        return RasterMetadata(
            indicator=indicator,
            pilot_region=pilot_region,
            crs="EPSG:4326",
            bbox=expected_bbox or (0.0, 0.0, 0.0, 0.0),
            stats={},
            valid=False,
            errors=["rasterio is not installed"],
        )

    try:
        with MemoryFile(data) as memfile, memfile.open() as dataset:
            crs = dataset.crs.to_string() if dataset.crs else "EPSG:4326"
            bounds = dataset.bounds
            bbox = (bounds.left, bounds.bottom, bounds.right, bounds.top)
            array = dataset.read(1, masked=True)
            valid_pixels = int(np.ma.count(array))
            total_pixels = int(array.size)
            nodata_ratio = 1.0 - (valid_pixels / total_pixels if total_pixels else 1.0)
            if nodata_ratio > max_nodata_ratio:
                errors.append(f"too much nodata ({nodata_ratio:.2%})")

            if valid_pixels:
                min_value = float(array.min())
                max_value = float(array.max())
                mean_value = float(array.mean())
                std_value = float(array.std())
            else:
                min_value = max_value = mean_value = std_value = 0.0
                errors.append("no valid pixels")

            if valid_pixels and not _value_range_ok(indicator, min_value, max_value):
                errors.append(f"values out of expected range ({min_value}..{max_value})")

            if expected_bbox is not None:
                west, south, east, north = expected_bbox
                if bounds.right < west or bounds.left > east or bounds.top < south or bounds.bottom > north:
                    errors.append("raster does not intersect pilot bbox")

            stats = {
                "min": min_value,
                "max": max_value,
                "mean": mean_value,
                "std": std_value,
                "valid_pixel_pct": round((1.0 - nodata_ratio) * 100, 2),
                "width": dataset.width,
                "height": dataset.height,
            }
    except Exception as exc:  # noqa: BLE001 - invalid raster bytes
        errors.append(f"invalid raster: {exc}")
        crs = "EPSG:4326"
        bbox = expected_bbox or (0.0, 0.0, 0.0, 0.0)
        stats = {}

    return RasterMetadata(
        indicator=indicator,
        pilot_region=pilot_region,
        crs=crs,
        bbox=bbox,
        stats=stats,
        valid=not errors,
        errors=errors,
    )


def mock_raster_bytes(
    *,
    width: int = 16,
    height: int = 16,
    value: float = 0.42,
    bbox: tuple[float, float, float, float] = (24.55, 41.05, 24.85, 41.25),
) -> bytes:
    """Build a tiny GeoTIFF for pipeline dry-run / mock mode."""
    if rasterio is None or MemoryFile is None:
        return b"MOCK_RASTER"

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
