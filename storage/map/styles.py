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


_INDICATOR_STYLE: dict[str, str] = {
    "ndvi": "sentinel_ndvi",
    "no2": "sentinel_no2",
    "aerosol": "sentinel_aerosol",
    "lst": "sentinel_lst",
}


def style_for_indicator(indicator: str | None) -> str:
    if not indicator:
        return "sentinel_ndvi"
    return _INDICATOR_STYLE.get(indicator, f"sentinel_{indicator}")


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
    vmin: float | None = None,
    vmax: float | None = None,
) -> np.ndarray:
    """Return RGBA uint8 array from scalar raster values.

    When ``vmin``/``vmax`` are provided, values are stretched onto the ramp's
    stop range so local contrast uses the full color scale instead of a narrow
    slice of absolute stops.
    """
    mask = np.isfinite(values)
    if nodata is not None and np.isfinite(nodata):
        mask &= values != nodata
    ramp = COLOR_RAMPS.get(style, COLOR_RAMPS["sentinel_ndvi"])
    if (
        vmin is not None
        and vmax is not None
        and np.isfinite(vmin)
        and np.isfinite(vmax)
        and vmax > vmin
    ):
        ramp_lo = float(ramp[0][0])
        ramp_hi = float(ramp[-1][0])
        stretched = ramp_lo + (values.astype(np.float64) - vmin) / (vmax - vmin) * (
            ramp_hi - ramp_lo
        )
        safe = np.where(mask, stretched, ramp_lo)
    else:
        safe = np.where(mask, values, ramp[0][0])
    rgba = _interpolate_ramp(safe, ramp)
    rgba[~mask, 3] = 0
    return rgba
