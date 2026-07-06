"""MapLibre / raster tile styling (ported from GeoServer SLD color ramps)."""

from __future__ import annotations

from typing import Any

import numpy as np

VECTOR_PAINT: dict[str, dict[str, dict[str, Any]]] = {
    "line": {
        "line": {
            "line-color": "#4c6ef5",
            "line-width": 1.5,
            "line-opacity": 0.85,
        },
    },
    "polygon": {
        "fill": {
            "fill-color": "#74c0fc",
            "fill-opacity": 0.25,
        },
        "line": {
            "line-color": "#1864ab",
            "line-width": 1.2,
            "line-opacity": 0.9,
        },
    },
    "point": {
        "circle": {
            "circle-radius": 6,
            "circle-stroke-color": "#ffffff",
            "circle-stroke-width": 1,
        },
    },
}

POINT_COLORS: dict[str, str] = {
    "poi_vulnerability": "#e03131",
    "aq_observations": "#1971c2",
}

COLOR_RAMPS: dict[str, list[tuple[float, tuple[int, int, int]]]] = {
    "sentinel_ndvi": [
        (0.0, (139, 69, 19)),
        (0.3, (244, 226, 133)),
        (0.8, (45, 106, 79)),
    ],
    "sentinel_no2": [
        (0.0, (255, 255, 255)),
        (0.0001, (254, 224, 139)),
        (0.0003, (217, 72, 1)),
    ],
    "sentinel_aerosol": [
        (0.0, (255, 255, 255)),
        (0.2, (255, 200, 100)),
        (0.8, (120, 40, 10)),
    ],
    "sentinel_lst": [
        (280.0, (49, 54, 149)),
        (300.0, (254, 224, 139)),
        (320.0, (165, 0, 38)),
    ],
    "landuse_corine": [
        (0.0, (200, 200, 200)),
        (1.0, (120, 180, 90)),
    ],
    "admin_boundaries": [
        (0.0, (255, 255, 255)),
        (1.0, (100, 100, 100)),
    ],
    "osm_roads": [
        (0.0, (200, 200, 200)),
        (1.0, (76, 110, 245)),
    ],
}


def _interpolate_ramp(values: np.ndarray, ramp: list[tuple[float, tuple[int, int, int]]]) -> np.ndarray:
    flat = values.astype(np.float64)
    out = np.zeros((*flat.shape, 4), dtype=np.uint8)
    out[..., 3] = 255
    stops = [stop for stop, _ in ramp]
    colors = np.array([color for _, color in ramp], dtype=np.float64)
    for channel in range(3):
        out[..., channel] = np.interp(flat, stops, colors[:, channel]).astype(np.uint8)
    return out


def apply_colormap(
    values: np.ndarray,
    *,
    style: str,
    nodata: float | None = None,
) -> np.ndarray:
    """Return RGBA uint8 array from scalar raster values."""
    mask = np.isfinite(values)
    if nodata is not None:
        mask &= values != nodata
    ramp = COLOR_RAMPS.get(style, COLOR_RAMPS["sentinel_ndvi"])
    rgba = _interpolate_ramp(np.nan_to_num(values, nan=ramp[0][0]), ramp)
    rgba[~mask, 3] = 0
    return rgba
