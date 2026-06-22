"""Extract reference geodata for GeoServer publication."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Literal

from pipelines.config import get_pipeline_settings
from sources.eea_landuse import fetch_landuse_features
from sources.inspire_boundaries import fetch_admin_boundaries
from sources.osm import fetch_geometries_in_bbox, osm_is_configured
from sources.pilot_regions import PILOT_REGIONS
from pipelines.async_bridge import run_async

logger = logging.getLogger(__name__)


ReferenceKind = Literal["osm_roads", "landuse", "admin_boundaries"]


@dataclass(frozen=True)
class ReferenceExtractBundle:
    kind: ReferenceKind
    pilot_region: str
    features: list[dict[str, Any]]


def _mock_osm_roads(region_id: str) -> list[dict[str, Any]]:
    region = next(item for item in PILOT_REGIONS if item.region_id == region_id)
    bbox = region.bbox
    west, south, east, north = bbox.west, bbox.south, bbox.east, bbox.north
    mid_lat = (south + north) / 2
    return [
        {
            "source_id": f"osm-way-{region_id}-1",
            "geometry": {
                "type": "LineString",
                "coordinates": [[west, mid_lat], [east, mid_lat]],
            },
            "properties": {"highway": "primary", "source": "osm-mock"},
        },
        {
            "source_id": f"osm-way-{region_id}-2",
            "geometry": {
                "type": "LineString",
                "coordinates": [[west, south + 0.03], [east, north - 0.03]],
            },
            "properties": {"highway": "secondary", "source": "osm-mock"},
        },
    ]


def _overpass_to_linestrings(result: Any) -> list[dict[str, Any]]:
    nodes: dict[int, tuple[float, float]] = {}
    features: list[dict[str, Any]] = []
    for element in result.elements:
        if element.element_type == "node" and element.latitude is not None and element.longitude is not None:
            nodes[element.element_id] = (element.longitude, element.latitude)

    for element in result.elements:
        if element.element_type != "way":
            continue
        highway = element.tags.get("highway")
        if not highway:
            continue
        coords = [nodes[node_id] for node_id in element.nodes if node_id in nodes]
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


def _fetch_osm_roads(region_id: str, *, use_mock: bool) -> list[dict[str, Any]]:
    if use_mock:
        return _mock_osm_roads(region_id)
    region = next(item for item in PILOT_REGIONS if item.region_id == region_id)
    try:
        result = run_async(fetch_geometries_in_bbox(region.bbox))
        return _overpass_to_linestrings(result)
    except Exception as exc:
        logger.warning(
            "Overpass fetch failed for %s; falling back to mock roads: %s",
            region_id,
            exc,
        )
        return _mock_osm_roads(region_id)


def extract_reference_geodata() -> ReferenceExtractBundle:
    """Bonobo extract node: yield reference vector bundles per pilot region."""
    settings = get_pipeline_settings()
    use_mock = settings.reference_use_mock or not osm_is_configured()

    for region in PILOT_REGIONS:
        roads = _fetch_osm_roads(region.region_id, use_mock=use_mock)
        yield ReferenceExtractBundle(
            kind="osm_roads",
            pilot_region=region.region_id,
            features=roads,
        )

    landuse = fetch_landuse_features(use_mock=use_mock or settings.reference_use_mock)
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
        yield ReferenceExtractBundle(
            kind="landuse",
            pilot_region=region.region_id,
            features=region_features,
        )

    boundaries = fetch_admin_boundaries(use_mock=use_mock or settings.reference_use_mock)
    for item in boundaries:
        yield ReferenceExtractBundle(
            kind="admin_boundaries",
            pilot_region=item.pilot_region,
            features=[
                {
                    "source_id": item.source_id,
                    "admin_level": item.admin_level,
                    "name": item.name,
                    "geometry": item.geometry,
                    "properties": item.properties,
                },
            ],
        )
