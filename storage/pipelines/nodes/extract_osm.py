"""Extract nodes — OpenStreetMap road network for downscaling."""

from __future__ import annotations

from dataclasses import dataclass

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from sources.osm import fetch_roads_in_bbox, osm_is_configured
from sources.pilot_regions import PILOT_REGIONS


@dataclass(frozen=True)
class OsmRoadNetworkReading:
    region_id: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    road_count: int
    highway_types: dict[str, int]


def _summarize_roads(region_id: str) -> OsmRoadNetworkReading:
    region = next(item for item in PILOT_REGIONS if item.region_id == region_id)
    result = run_async(fetch_roads_in_bbox(region.bbox))
    highway_types: dict[str, int] = {}
    for element in result.elements:
        if element.element_type != "way":
            continue
        highway = element.tags.get("highway")
        if highway:
            highway_types[highway] = highway_types.get(highway, 0) + 1

    return OsmRoadNetworkReading(
        region_id=region.region_id,
        municipality=region.municipality,
        pilot_case=region.pilot_case,
        country_code=region.country_code,
        road_count=sum(highway_types.values()),
        highway_types=highway_types,
    )


def extract_osm_road_networks() -> OsmRoadNetworkReading:
    """Bonobo extract node: yield OSM road-network summaries per pilot region."""
    if not osm_is_configured():
        raise RuntimeError(
            "OpenStreetMap client is not configured (set OSM_OVERPASS_URL and OSM_USER_AGENT)",
        )

    for region in PILOT_REGIONS:
        yield _summarize_roads(region.region_id)
