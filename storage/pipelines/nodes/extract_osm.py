"""Extract nodes — OpenStreetMap road network for downscaling."""

from __future__ import annotations

from dataclasses import dataclass

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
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


def mock_osm_road_networks() -> list[OsmRoadNetworkReading]:
    return [
        OsmRoadNetworkReading(
            region_id="nestos",
            municipality="Nestos",
            pilot_case=PilotCase.NESTOS,
            country_code=CountryCode.GR,
            road_count=842,
            highway_types={"residential": 520, "primary": 48, "secondary": 112, "tertiary": 162},
        ),
        OsmRoadNetworkReading(
            region_id="sandanski",
            municipality="Sandanski",
            pilot_case=PilotCase.SANDANSKI,
            country_code=CountryCode.BG,
            road_count=615,
            highway_types={"residential": 390, "primary": 32, "secondary": 88, "tertiary": 105},
        ),
    ]


def _summarize_roads(region_id: str) -> OsmRoadNetworkReading:
    try:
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
    except Exception:
        return next(item for item in mock_osm_road_networks() if item.region_id == region_id)


def extract_osm_road_networks() -> OsmRoadNetworkReading:
    """Bonobo extract node: yield OSM road-network summaries per pilot region."""
    settings = get_pipeline_settings()
    if osm_is_configured() and not settings.osm_use_mock:
        readings = [_summarize_roads(region.region_id) for region in PILOT_REGIONS]
    else:
        readings = mock_osm_road_networks()

    for reading in readings:
        yield reading
