"""Live neighbourhood covariates from PostGIS reference layers and rasters."""

from __future__ import annotations

import logging
import math
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ml.data.async_bridge import run_async, run_with_session

logger = logging.getLogger(__name__)

# Cell half-size for density queries when west/east not present (degrees).
_DEFAULT_HALF_CELL_DEG = 0.005

_URBAN_LANDUSE_CLASSES = (
    "urban",
    "continuous urban fabric",
    "discontinuous urban fabric",
    "industrial",
    "commercial",
    "residential",
    "111",
    "112",
    "121",
)


def _cell_bbox(row: Any) -> tuple[float, float, float, float]:
    lon = float(getattr(row, "longitude"))
    lat = float(getattr(row, "latitude"))
    west = getattr(row, "west", None)
    east = getattr(row, "east", None)
    south = getattr(row, "south", None)
    north = getattr(row, "north", None)
    if None not in (west, east, south, north):
        return float(west), float(south), float(east), float(north)
    h = _DEFAULT_HALF_CELL_DEG
    return lon - h, lat - h, lon + h, lat + h


def _pilot_key(pilot_case: str) -> str:
    return str(pilot_case).strip().lower()


async def _road_density_for_cells(
    session: AsyncSession,
    cells: list[dict[str, Any]],
) -> list[float]:
    densities: list[float] = []
    for cell in cells:
        west, south, east, north = cell["bbox"]
        pilot = cell["pilot"]
        # km of road / km² of cell
        sql = text(
            """
            WITH cell AS (
              SELECT ST_SetSRID(ST_MakeEnvelope(:west, :south, :east, :north), 4326) AS geom
            ),
            clipped AS (
              SELECT ST_Intersection(r.geom, cell.geom) AS geom
              FROM reference_osm_roads r, cell
              WHERE r.pilot_region = :pilot
                AND ST_Intersects(r.geom, cell.geom)
            )
            SELECT
              COALESCE(SUM(ST_Length(geom::geography)), 0) AS road_m,
              ST_Area(cell.geom::geography) AS area_m2
            FROM clipped, cell
            GROUP BY cell.geom
            """,
        )
        result = await session.execute(
            sql,
            {"west": west, "south": south, "east": east, "north": north, "pilot": pilot},
        )
        row = result.mappings().first()
        if row is None:
            densities.append(float("nan"))
            continue
        road_m = float(row["road_m"] or 0.0)
        area_m2 = float(row["area_m2"] or 0.0)
        if area_m2 <= 0:
            densities.append(float("nan"))
            continue
        densities.append((road_m / 1000.0) / (area_m2 / 1_000_000.0))
    return densities


async def _urban_share_for_cells(
    session: AsyncSession,
    cells: list[dict[str, Any]],
) -> list[float]:
    shares: list[float] = []
    urban_pattern = "|".join(_URBAN_LANDUSE_CLASSES)
    for cell in cells:
        west, south, east, north = cell["bbox"]
        pilot = cell["pilot"]
        sql = text(
            """
            WITH cell AS (
              SELECT ST_SetSRID(ST_MakeEnvelope(:west, :south, :east, :north), 4326) AS geom
            ),
            urban AS (
              SELECT ST_Intersection(l.geom, cell.geom) AS geom
              FROM reference_landuse l, cell
              WHERE l.pilot_region = :pilot
                AND ST_Intersects(l.geom, cell.geom)
                AND (
                  lower(coalesce(l.landuse_class, '')) ~* :urban_pattern
                  OR lower(coalesce(l.properties->>'landuse', '')) ~* :urban_pattern
                )
            )
            SELECT
              COALESCE(SUM(ST_Area(geom::geography)), 0) AS urban_m2,
              ST_Area(cell.geom::geography) AS area_m2
            FROM urban, cell
            GROUP BY cell.geom
            """,
        )
        result = await session.execute(
            sql,
            {
                "west": west,
                "south": south,
                "east": east,
                "north": north,
                "pilot": pilot,
                "urban_pattern": urban_pattern,
            },
        )
        row = result.mappings().first()
        if row is None:
            shares.append(float("nan"))
            continue
        urban_m2 = float(row["urban_m2"] or 0.0)
        area_m2 = float(row["area_m2"] or 0.0)
        if area_m2 <= 0:
            shares.append(0.0)
            continue
        shares.append(float(np.clip(urban_m2 / area_m2, 0.0, 1.0)))
    return shares


async def _sample_indicator_at_points(
    session: AsyncSession,
    *,
    indicator: str,
    points: list[dict[str, Any]],
) -> list[float]:
    """Sample latest environmental raster (PostGIS tile) at cell centroids."""
    values: list[float] = []
    for point in points:
        lon = point["lon"]
        lat = point["lat"]
        pilot = point["pilot"]
        sql = text(
            """
            SELECT ST_Value(t.rast, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)) AS value
            FROM environmental_raster_layers l
            JOIN environmental_raster_tiles t ON t.layer_id = l.id
            WHERE l.indicator = :indicator
              AND l.pilot_region = :pilot
            ORDER BY l.observed_at DESC
            LIMIT 1
            """,
        )
        result = await session.execute(
            sql,
            {"lon": lon, "lat": lat, "indicator": indicator, "pilot": pilot},
        )
        row = result.mappings().first()
        if row is None or row["value"] is None:
            values.append(float("nan"))
            continue
        try:
            values.append(float(row["value"]))
        except (TypeError, ValueError):
            values.append(float("nan"))
    return values


async def _attach_live_covariates_async(grid: pd.DataFrame) -> pd.DataFrame:
    if grid.empty:
        return grid.copy()

    cells: list[dict[str, Any]] = []
    points: list[dict[str, Any]] = []
    for row in grid.itertuples(index=False):
        pilot = _pilot_key(str(getattr(row, "pilot_case")))
        lon = float(getattr(row, "longitude"))
        lat = float(getattr(row, "latitude"))
        cells.append({"bbox": _cell_bbox(row), "pilot": pilot})
        points.append({"lon": lon, "lat": lat, "pilot": pilot})

    async def _load(session: AsyncSession) -> dict[str, list[float]]:
        road = await _road_density_for_cells(session, cells)
        urban = await _urban_share_for_cells(session, cells)
        elev = await _sample_indicator_at_points(session, indicator="dem", points=points)
        ndvi = await _sample_indicator_at_points(session, indicator="ndvi", points=points)
        no2 = await _sample_indicator_at_points(session, indicator="no2", points=points)
        return {
            "osm_road_density": road,
            "landuse_urban_share": urban,
            "topo_elevation": elev,
            "sat_ndvi_mean": ndvi,
            "sat_no2_mean": no2,
        }

    samples = await run_with_session(_load)
    frame = grid.copy()
    for column, values in samples.items():
        frame[column] = values

    missing_cols = [
        col
        for col, values in samples.items()
        if not values or all(isinstance(v, float) and math.isnan(v) for v in values)
    ]
    if missing_cols:
        raise ValueError(
            "Live neighbourhood covariates incomplete "
            f"(all-NaN columns: {', '.join(missing_cols)}). "
            "Ensure reference_geodata (OSM/landuse), dem_openeo, and sentinel_openeo "
            "have ingested data for the pilot regions.",
        )
    return frame


def attach_live_covariates(grid: pd.DataFrame) -> pd.DataFrame:
    """Attach DEM / OSM / Sentinel / land-use covariates from PostGIS.

    Fails loudly when required live layers are missing (no synthetic fill).
    """
    try:
        return run_async(_attach_live_covariates_async(grid))
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            "Failed to attach live neighbourhood covariates from PostGIS/Garage: "
            f"{exc}. Run reference_geodata, dem_openeo, and sentinel_openeo first, "
            "or set use_synthetic_covariates=True for offline CI only.",
        ) from exc
