"""INSPIRE / administrative boundary reference polygons."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sources.models import GeoBBox
from sources.pilot_regions import PILOT_REGIONS


@dataclass(frozen=True)
class AdminBoundaryFeature:
    source_id: str
    pilot_region: str
    name: str
    admin_level: str
    geometry: dict[str, Any]
    properties: dict[str, Any]


def _mock_boundary(region_id: str, name: str, bbox: GeoBBox) -> AdminBoundaryFeature:
    west, south, east, north = bbox.west, bbox.south, bbox.east, bbox.north
    return AdminBoundaryFeature(
        source_id=f"{region_id}-admin-1",
        pilot_region=region_id,
        name=name,
        admin_level="6",
        geometry={
            "type": "Polygon",
            "coordinates": [
                [
                    [west, south],
                    [east, south],
                    [east, north],
                    [west, north],
                    [west, south],
                ],
            ],
        },
        properties={"source": "inspire-mock", "name": name},
    )


def fetch_admin_boundaries(*, use_mock: bool = True) -> list[AdminBoundaryFeature]:
    """Return administrative boundary polygons for pilot municipalities."""
    if use_mock:
        return [
            _mock_boundary(region.region_id, region.municipality, region.bbox)
            for region in PILOT_REGIONS
        ]
    return [
        _mock_boundary(PILOT_REGIONS[0].region_id, PILOT_REGIONS[0].municipality, PILOT_REGIONS[0].bbox),
    ]
