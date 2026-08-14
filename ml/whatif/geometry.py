"""Lightweight GeoJSON helpers for what-if spatial interventions (no PostGIS)."""

from __future__ import annotations

from typing import Any

from ml.whatif.errors import InvalidInterventionError
from sources.pilot_regions import PILOT_REGIONS

ALLOWED_GEOMETRY_TYPES = frozenset({"Polygon", "LineString"})

_PILOT_BBOX: dict[str, tuple[float, float, float, float]] = {
    region.region_id: (
        region.bbox.west,
        region.bbox.south,
        region.bbox.east,
        region.bbox.north,
    )
    for region in PILOT_REGIONS
}


def validate_geojson_geometry(geometry: Any) -> dict[str, Any] | None:
    """Return a normalized GeoJSON geometry dict, or None when absent."""
    if geometry is None:
        return None
    if not isinstance(geometry, dict):
        raise InvalidInterventionError("intervention geometry must be a GeoJSON object")
    geom_type = geometry.get("type")
    if geom_type not in ALLOWED_GEOMETRY_TYPES:
        raise InvalidInterventionError(
            f"intervention geometry type must be Polygon or LineString, got {geom_type!r}",
        )
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or not coordinates:
        raise InvalidInterventionError("intervention geometry requires non-empty coordinates")
    return {"type": geom_type, "coordinates": coordinates}


def _point_in_bbox(lon: float, lat: float, bbox: tuple[float, float, float, float]) -> bool:
    west, south, east, north = bbox
    return west <= lon <= east and south <= lat <= north


def _point_in_any_pilot(lon: float, lat: float, pilot_cases: tuple[str, ...] | None) -> bool:
    cases = pilot_cases if pilot_cases is not None else tuple(_PILOT_BBOX.keys())
    for pilot in cases:
        bbox = _PILOT_BBOX.get(pilot)
        if bbox and _point_in_bbox(lon, lat, bbox):
            return True
    return False


def _iter_positions(geometry: dict[str, Any]) -> list[tuple[float, float]]:
    geom_type = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if geom_type == "LineString":
        return [(float(c[0]), float(c[1])) for c in coordinates]
    if geom_type == "Polygon" and coordinates:
        return [(float(c[0]), float(c[1])) for c in coordinates[0]]
    return []


def assert_geometry_within_pilots(
    geometry: dict[str, Any] | None,
    pilot_cases: tuple[str, ...] | None,
) -> None:
    """Reject intervention zones that fall outside supported pilot AOIs."""
    if geometry is None:
        return
    positions = _iter_positions(geometry)
    if not positions:
        raise InvalidInterventionError("intervention geometry has no coordinates")
    for lon, lat in positions:
        if not _point_in_any_pilot(lon, lat, pilot_cases):
            raise InvalidInterventionError(
                "intervention geometry must lie within a supported pilot AOI "
                f"(got coordinate {lon}, {lat})",
            )


def _point_in_ring(lon: float, lat: float, ring: list[Any]) -> bool:
    """Ray-casting point-in-polygon for a single linear ring."""
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = float(ring[i][0]), float(ring[i][1])
        xj, yj = float(ring[j][0]), float(ring[j][1])
        intersects = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-15) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def point_in_polygon(lon: float, lat: float, coordinates: list[Any]) -> bool:
    """True if point is inside the outer ring and outside holes."""
    if not coordinates:
        return False
    if not _point_in_ring(lon, lat, coordinates[0]):
        return False
    for hole in coordinates[1:]:
        if _point_in_ring(lon, lat, hole):
            return False
    return True


def _dist_point_to_segment(
    lon: float,
    lat: float,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
) -> float:
    dx = x2 - x1
    dy = y2 - y1
    if dx == 0 and dy == 0:
        return ((lon - x1) ** 2 + (lat - y1) ** 2) ** 0.5
    t = max(0.0, min(1.0, ((lon - x1) * dx + (lat - y1) * dy) / (dx * dx + dy * dy)))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return ((lon - proj_x) ** 2 + (lat - proj_y) ** 2) ** 0.5


def point_near_line(
    lon: float,
    lat: float,
    coordinates: list[Any],
    *,
    buffer_deg: float = 0.01,
) -> bool:
    """True if point is within buffer_deg of any LineString segment (~1 km default)."""
    if len(coordinates) < 2:
        return False
    for i in range(len(coordinates) - 1):
        x1, y1 = float(coordinates[i][0]), float(coordinates[i][1])
        x2, y2 = float(coordinates[i + 1][0]), float(coordinates[i + 1][1])
        if _dist_point_to_segment(lon, lat, x1, y1, x2, y2) <= buffer_deg:
            return True
    return False


def point_in_geometry(
    lon: float,
    lat: float,
    geometry: dict[str, Any],
    *,
    line_buffer_deg: float = 0.01,
) -> bool:
    geom_type = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if geom_type == "Polygon":
        return point_in_polygon(lon, lat, coordinates)
    if geom_type == "LineString":
        return point_near_line(lon, lat, coordinates, buffer_deg=line_buffer_deg)
    return False
