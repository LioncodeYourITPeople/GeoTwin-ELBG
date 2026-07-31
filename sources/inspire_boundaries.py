"""Administrative boundary reference polygons from OpenStreetMap."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from shapely.geometry import LineString, mapping, shape
from shapely.ops import linemerge, polygonize, unary_union

from sources.models import GeoBBox
from sources.osm import OsmElement, OsmQueryResult, osm_is_configured, overpass_query
from sources.pilot_regions import PILOT_REGIONS

# GR municipalities often use 6–8; BG municipalities commonly use 5–6.
_ADMIN_LEVEL_RE = "^(5|6|7|8|9)$"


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


def _coords_from_member_geometry(raw: Any) -> list[tuple[float, float]]:
    if not isinstance(raw, list):
        return []
    coords: list[tuple[float, float]] = []
    for point in raw:
        if not isinstance(point, dict):
            continue
        lat = point.get("lat")
        lon = point.get("lon")
        if lat is None or lon is None:
            continue
        coords.append((float(lon), float(lat)))
    return coords


def _geojson_from_relation_members(members: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Build Polygon/MultiPolygon from Overpass ``out geom`` relation members."""
    lines: list[LineString] = []
    for member in members:
        if not isinstance(member, dict):
            continue
        if member.get("type") != "way":
            continue
        role = str(member.get("role") or "outer")
        if role not in {"outer", ""}:
            continue
        coords = _coords_from_member_geometry(member.get("geometry"))
        if len(coords) < 2:
            continue
        lines.append(LineString(coords))
    if not lines:
        return None
    merged = linemerge(lines)
    polys = list(polygonize(merged))
    if not polys:
        # Fallback: close each line that is already nearly a ring.
        for line in lines:
            ring = list(line.coords)
            if ring[0] != ring[-1]:
                ring.append(ring[0])
            if len(ring) >= 4:
                try:
                    from shapely.geometry import Polygon

                    poly = Polygon(ring)
                    if poly.is_valid and not poly.is_empty:
                        polys.append(poly)
                except Exception:
                    continue
    if not polys:
        return None
    geom = unary_union(polys)
    if geom.is_empty:
        return None
    return mapping(geom)


def _geometry_for_element(element: OsmElement) -> dict[str, Any] | None:
    ring = _ring_from_geometry(element.geometry)
    if ring is not None:
        return {"type": "Polygon", "coordinates": [ring]}
    if element.element_type == "relation" and element.members:
        return _geojson_from_relation_members(list(element.members))
    return None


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
        geometry = _geometry_for_element(element)
        if geometry is None:
            continue
        # Drop empty / invalid geometries.
        try:
            if shape(geometry).is_empty:
                continue
        except Exception:
            continue
        features.append(
            AdminBoundaryFeature(
                source_id=f"osm-{element.element_type}-{element.element_id}",
                pilot_region=region_id,
                name=name,
                admin_level=str(admin_level),
                geometry=geometry,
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
      relation["boundary"="administrative"]["admin_level"~"{_ADMIN_LEVEL_RE}"]({bbox.to_overpass_bbox()});
      way["boundary"="administrative"]["admin_level"~"{_ADMIN_LEVEL_RE}"]({bbox.to_overpass_bbox()});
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
