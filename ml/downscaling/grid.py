"""Neighbourhood grid generation for pilot municipalities."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from sources.pilot_regions import PILOT_REGIONS, PilotRegion


@dataclass(frozen=True, slots=True)
class GridCell:
    cell_id: str
    pilot_case: str
    municipality: str
    longitude: float
    latitude: float
    west: float
    south: float
    east: float
    north: float


def _region_for_pilot(pilot_case: str) -> PilotRegion:
    for region in PILOT_REGIONS:
        if region.pilot_case.value == pilot_case or region.region_id == pilot_case:
            return region
    raise ValueError(f"Unknown pilot_case: {pilot_case}")


def build_neighbourhood_grid(
    pilot_cases: tuple[str, ...] | list[str],
    *,
    grid_deg: float = 0.01,
) -> pd.DataFrame:
    """Build cell centroids covering each pilot bbox."""
    if grid_deg <= 0:
        raise ValueError("grid_deg must be > 0")

    rows: list[dict[str, float | str]] = []
    for pilot in pilot_cases:
        region = _region_for_pilot(str(pilot))
        bbox = region.bbox
        lon_edges = np.arange(bbox.west, bbox.east, grid_deg)
        lat_edges = np.arange(bbox.south, bbox.north, grid_deg)
        if lon_edges.size == 0 or lat_edges.size == 0:
            continue
        for i, west in enumerate(lon_edges):
            east = min(west + grid_deg, bbox.east)
            for j, south in enumerate(lat_edges):
                north = min(south + grid_deg, bbox.north)
                lon = float((west + east) / 2.0)
                lat = float((south + north) / 2.0)
                rows.append(
                    {
                        "cell_id": f"{region.region_id}-{i:03d}-{j:03d}",
                        "pilot_case": region.pilot_case.value,
                        "municipality": region.municipality,
                        "longitude": lon,
                        "latitude": lat,
                        "west": float(west),
                        "south": float(south),
                        "east": float(east),
                        "north": float(north),
                    },
                )

    if not rows:
        return pd.DataFrame(
            columns=[
                "cell_id",
                "pilot_case",
                "municipality",
                "longitude",
                "latitude",
                "west",
                "south",
                "east",
                "north",
            ],
        )
    return pd.DataFrame(rows)
