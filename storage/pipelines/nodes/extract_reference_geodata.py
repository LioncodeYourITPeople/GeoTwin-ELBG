"""Extract reference geodata for PostGIS map publication."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Literal

from pipelines.async_bridge import run_async
from sources.eea_landuse import fetch_landuse_features
from sources.osm import fetch_roads_in_bbox, osm_is_configured
from sources.pilot_regions import PILOT_REGIONS

logger = logging.getLogger(__name__)

ReferenceKind = Literal["osm_roads", "landuse", "admin_boundaries"]


@dataclass(frozen=True)
class ReferenceExtractBundle:
    kind: ReferenceKind
    pilot_region: str
    features: list[dict[str, Any]]


def _overpass_to_linestrings(result: Any) -> list[dict[str, Any]]:
    """Build LineStrings from Overpass ways, preferring inline `out geom` coordinates."""
    nodes: dict[int, tuple[float, float]] = {}
    for element in result.elements:
        if (
            element.element_type == "node"
            and element.latitude is not None
            and element.longitude is not None
        ):
            nodes[element.element_id] = (element.longitude, element.latitude)

    features: list[dict[str, Any]] = []
    for element in result.elements:
        if element.element_type != "way":
            continue
        highway = element.tags.get("highway")
        if not highway:
            continue

        if len(element.geometry) >= 2:
            coords = [[lon, lat] for lon, lat in element.geometry]
        else:
            coords = [
                [nodes[node_id][0], nodes[node_id][1]]
                for node_id in element.nodes
                if node_id in nodes
            ]
        if len(coords) < 2:
            continue

        features.append(
            {
                "source_id": f"osm-way-{element.element_id}",
                "geometry": {"type": "LineString", "coordinates": coords},
                "properties": {**element.tags, "source": "osm"},
            },
        )
    return features


def _fetch_osm_roads(region_id: str) -> list[dict[str, Any]]:
    if not osm_is_configured():
        raise RuntimeError(
            "OpenStreetMap client is not configured (set OSM_OVERPASS_URL and OSM_USER_AGENT)",
        )

    region = next(item for item in PILOT_REGIONS if item.region_id == region_id)
    result = run_async(fetch_roads_in_bbox(region.bbox))
    features = _overpass_to_linestrings(result)
    if not features:
        raise RuntimeError(f"Overpass returned no road geometries for {region_id!r}")
    logger.info("Fetched %s OSM roads for %s", len(features), region_id)
    return features


def extract_reference_geodata() -> ReferenceExtractBundle:
    """Bonobo extract node: yield reference vector bundles per pilot region."""
    for region in PILOT_REGIONS:
        roads = _fetch_osm_roads(region.region_id)
        yield ReferenceExtractBundle(
            kind="osm_roads",
            pilot_region=region.region_id,
            features=roads,
        )

    landuse = fetch_landuse_features()
    for region in PILOT_REGIONS:
        region_features = [
            {
                "source_id": item.source_id,
                "landuse_class": item.landuse_class,
                "geometry": item.geometry,
                "properties": item.properties,
            }
            for item in landuse
            if item.pilot_region == region.region_id
        ]
        if not region_features:
            raise RuntimeError(
                f"No Corine/OSM land-use features for {region.region_id!r} "
                "(set CORINE_LANDUSE_PATH or CORINE_<PILOT>_PATH, or check Overpass)",
            )
        yield ReferenceExtractBundle(
            kind="landuse",
            pilot_region=region.region_id,
            features=region_features,
        )

    from sources.inspire_boundaries import (
        fetch_admin_boundaries,
        fetch_admin_boundaries_in_bbox,
    )
    import time

    boundary_results: dict[str, Any] = {}
    for index, region in enumerate(PILOT_REGIONS):
        if index:
            time.sleep(8)  # Overpass rate limits when chaining many queries
        boundary_results[region.region_id] = run_async(
            fetch_admin_boundaries_in_bbox(region.bbox),
        )
    boundaries = fetch_admin_boundaries(boundary_results)
    for region in PILOT_REGIONS:
        region_features = [
            {
                "source_id": item.source_id,
                "admin_level": item.admin_level,
                "name": item.name,
                "geometry": item.geometry,
                "properties": item.properties,
            }
            for item in boundaries
            if item.pilot_region == region.region_id
        ]
        if not region_features:
            raise RuntimeError(
                f"No administrative boundaries for {region.region_id!r}",
            )
        yield ReferenceExtractBundle(
            kind="admin_boundaries",
            pilot_region=region.region_id,
            features=region_features,
        )
