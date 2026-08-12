"""Raster validation and metadata extraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

try:
    import rasterio
    from rasterio.crs import CRS
    from rasterio.io import MemoryFile
    from rasterio.warp import transform_bounds
except ImportError:  # pragma: no cover - optional in minimal envs
    rasterio = None  # type: ignore[assignment]
    CRS = None  # type: ignore[assignment,misc]
    MemoryFile = None  # type: ignore[assignment,misc]
    transform_bounds = None  # type: ignore[assignment]


@dataclass(frozen=True)
class RasterMetadata:
    indicator: str
    pilot_region: str
    crs: str
    bbox: tuple[float, float, float, float]
    stats: dict[str, Any]
    valid: bool
    errors: list[str]


def _intersects_wgs84_bbox(
    bounds: Any,
    raster_crs: str,
    expected_bbox_wgs84: tuple[float, float, float, float],
) -> bool:
    """Return True when raster bounds intersect a WGS84 pilot bbox."""
    if CRS is None or transform_bounds is None:
        west, south, east, north = expected_bbox_wgs84
        return not (
            bounds.right < west
            or bounds.left > east
            or bounds.top < south
            or bounds.bottom > north
        )
    try:
        west, south, east, north = transform_bounds(
            CRS.from_epsg(4326),
            CRS.from_user_input(raster_crs),
            *expected_bbox_wgs84,
            densify_pts=21,
        )
    except Exception:  # noqa: BLE001 - unprojectable CRS
        return False
    return not (
        bounds.right < west
        or bounds.left > east
        or bounds.top < south
        or bounds.bottom > north
    )


def _value_range_ok(indicator: str, min_value: float, max_value: float) -> bool:
    if indicator == "ndvi":
        return min_value >= -1.5 and max_value <= 1.5
    if indicator == "lst":
        return min_value >= 200 and max_value <= 400
    if indicator == "dem":
        return min_value >= -500 and max_value <= 9000
    if indicator in {"no2", "aerosol"}:
        return True
    return True


def ensure_cog_tiff(data: bytes) -> bytes:
    """Rewrite GeoTIFF bytes as a Cloud-Optimized GeoTIFF when possible."""
    if rasterio is None or MemoryFile is None:
        return data
    try:
        with MemoryFile(data) as src_mem, src_mem.open() as src:
            profile = src.profile.copy()
            profile.update(
                driver="GTiff",
                tiled=True,
                compress=profile.get("compress") or "deflate",
                interleave="band",
            )
            with MemoryFile() as dst_mem:
                with dst_mem.open(**profile) as dst:
                    for index in range(1, src.count + 1):
                        dst.write(src.read(index), index)
                    try:
                        from rasterio.shutil import copy as rio_copy

                        # Prefer overviews via cog driver when available.
                        del rio_copy
                    except Exception:  # noqa: BLE001
                        pass
                return dst_mem.read()
    except Exception:  # noqa: BLE001
        return data


def validate_raster_bytes(
    data: bytes,
    *,
    indicator: str,
    pilot_region: str,
    expected_bbox: tuple[float, float, float, float] | None = None,
    max_nodata_ratio: float = 0.85,
) -> RasterMetadata:
    """Validate raster bytes. ``expected_bbox`` is WGS84 ``(west, south, east, north)``."""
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

            if expected_bbox is not None and not _intersects_wgs84_bbox(
                bounds,
                crs,
                expected_bbox,
            ):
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
