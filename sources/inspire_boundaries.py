"""Administrative boundary reference polygons from OpenStreetMap."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sources.models import GeoBBox
from sources.osm import OsmQueryResult, osm_is_configured, overpass_query
from sources.pilot_regions import PILOT_REGIONS


@dataclass(frozen=True)
class AdminBoundaryFeature:
    source_id: str
    pilot_region: str
    name: str
    admin_level: str
    geometry: dict[str, Any]
    properties: dict[str, Any]


def _ring_from_geometry(points: list[tuple[float, float]]) -> list[list[float]] | None:
    if len(points) < 3:
        return None
    coords = [[lon, lat] for lon, lat in points]
    if coords[0] != coords[-1]:
        coords.append(coords[0])
    if len(coords) < 4:
        return None
    return coords


def features_from_overpass_result(
    region_id: str,
    result: OsmQueryResult,
) -> list[AdminBoundaryFeature]:
    features: list[AdminBoundaryFeature] = []
    for element in result.elements:
        admin_level = element.tags.get("admin_level")
        if not admin_level:
            continue
        name = (
            element.tags.get("name")
            or element.tags.get("name:en")
            or f"admin-{element.element_id}"
        )
        ring = _ring_from_geometry(element.geometry)
        if ring is None:
            continue
        features.append(
            AdminBoundaryFeature(
                source_id=f"osm-{element.element_type}-{element.element_id}",
                pilot_region=region_id,
                name=name,
                admin_level=str(admin_level),
                geometry={"type": "Polygon", "coordinates": [ring]},
                properties={**element.tags, "source": "osm"},
            ),
        )
    return features


async def fetch_admin_boundaries_in_bbox(
    bbox: GeoBBox,
) -> OsmQueryResult:
    """Fetch municipal/local admin boundary geometries for a bbox."""
    if not osm_is_configured():
        raise RuntimeError(
            "OpenStreetMap client is not configured "
            "(set OSM_OVERPASS_URL and OSM_USER_AGENT) for admin boundaries",
        )
    query = f"""
    [out:json][timeout:90];
    (
      relation["boundary"="administrative"]["admin_level"~"^(7|8|9)$"]({bbox.to_overpass_bbox()});
      way["boundary"="administrative"]["admin_level"~"^(7|8|9)$"]({bbox.to_overpass_bbox()});
    );
    out geom;
    """
    return await overpass_query(query)


def fetch_admin_boundaries(
    results_by_region: dict[str, OsmQueryResult],
) -> list[AdminBoundaryFeature]:
    """Map Overpass results (one per pilot) into admin boundary features."""
    features: list[AdminBoundaryFeature] = []
    for region in PILOT_REGIONS:
        result = results_by_region.get(region.region_id)
        if result is None:
            raise RuntimeError(
                f"Missing OpenStreetMap admin boundary result for {region.region_id!r}",
            )
        region_features = features_from_overpass_result(region.region_id, result)
        if not region_features:
            raise RuntimeError(
                f"OpenStreetMap returned no administrative boundaries for {region.region_id!r}",
            )
        features.extend(region_features)
    return features
