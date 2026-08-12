"""Covariates for neighbourhood downscaling cells."""

from __future__ import annotations

import numpy as np
import pandas as pd

from sources.cams.pilot import PILOT_SITES

FEATURE_COLUMNS: tuple[str, ...] = (
    "topo_elevation",
    "osm_road_density",
    "sat_ndvi_mean",
    "sat_no2_mean",
    "landuse_urban_share",
)


def _pilot_centroid(pilot_case: str) -> tuple[float, float]:
    for site in PILOT_SITES:
        if site.municipality.lower() == pilot_case.lower() or pilot_case.lower() in site.site_id:
            return site.longitude, site.latitude
    # Fallback to cell mean later if unknown.
    return 24.7, 41.1


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    radius = 6371.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2) ** 2
    return float(2 * radius * np.arcsin(np.sqrt(a)))


def require_live_covariates(grid: pd.DataFrame) -> pd.DataFrame:
    """Validate that live DEM / land-use / satellite columns are present.

    Does not invent synthetic proxies on the production path.
    """
    if grid.empty:
        return grid.copy()
    missing = [col for col in FEATURE_COLUMNS if col not in grid.columns]
    if missing:
        raise ValueError(
            "Live neighbourhood covariates are required "
            f"(missing columns: {', '.join(missing)}). "
            "Attach DEM / OSM / Sentinel / land-use rasters, or set "
            "use_synthetic_covariates=True for offline CI only.",
        )
    return grid.copy()


def attach_synthetic_covariates(grid: pd.DataFrame) -> pd.DataFrame:
    """Attach DEM / OSM / Sentinel-style proxies for offline CI only.

    Deterministic spatial fields keep tests reproducible. Do not call this on
    the live downscaling path — use ``require_live_covariates`` instead.
    """
    if grid.empty:
        return grid.copy()

    frame = grid.copy()
    elevations: list[float] = []
    road_densities: list[float] = []
    ndvi_values: list[float] = []
    no2_sat_values: list[float] = []
    landuse_urban: list[float] = []

    for row in frame.itertuples(index=False):
        pilot = str(getattr(row, "pilot_case"))
        lon = float(getattr(row, "longitude"))
        lat = float(getattr(row, "latitude"))
        center_lon, center_lat = _pilot_centroid(pilot)
        dist_km = _haversine_km(lon, lat, center_lon, center_lat)

        # Gentle topographic gradient + local relief.
        elevation = 50.0 + (lat - 41.0) * 400.0 + (lon - 24.0) * 80.0 + np.sin(lon * 20) * 15.0
        # Road density higher near municipal centres.
        road_density = max(0.05, 1.4 * np.exp(-dist_km / 4.0) + 0.1 * np.cos(lat * 30))
        # NDVI lower in denser road areas; NO2 satellite proxy rises with roads.
        ndvi = float(np.clip(0.65 - 0.35 * road_density + 0.05 * np.sin(lat * 40), 0.05, 0.9))
        no2_sat = float(np.clip(8.0 + 25.0 * road_density + (elevation / 200.0), 5.0, 80.0))
        urban = float(np.clip(road_density / 1.5, 0.0, 1.0))

        elevations.append(float(elevation))
        road_densities.append(float(road_density))
        ndvi_values.append(ndvi)
        no2_sat_values.append(no2_sat)
        landuse_urban.append(urban)

    frame["topo_elevation"] = elevations
    frame["osm_road_density"] = road_densities
    frame["sat_ndvi_mean"] = ndvi_values
    frame["sat_no2_mean"] = no2_sat_values
    frame["landuse_urban_share"] = landuse_urban
    return frame


def attach_covariates(grid: pd.DataFrame, *, use_synthetic: bool) -> pd.DataFrame:
    """Attach covariates for the selected mode (synthetic opt-in vs live)."""
    if use_synthetic:
        return attach_synthetic_covariates(grid)
    from ml.downscaling.live_covariates import attach_live_covariates

    featured = attach_live_covariates(grid)
    return require_live_covariates(featured)
