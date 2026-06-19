"""Transform nodes — OSM road network summaries to Garage sidecars."""

from datetime import UTC, datetime
from typing import Any

from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract_osm import OsmRoadNetworkReading


def transform_osm_road_network(reading: OsmRoadNetworkReading) -> dict[str, Any]:
    """Bonobo transform node: OSM summary → JSON sidecar payload."""
    settings = get_pipeline_settings()
    return {
        "source": "OpenStreetMap",
        "type": "roadNetworkSummary",
        "regionId": reading.region_id,
        "municipality": reading.municipality,
        "pilotCase": reading.pilot_case.value,
        "countryCode": reading.country_code.value,
        "roadCount": reading.road_count,
        "highwayTypes": reading.highway_types,
        "ingestedAt": datetime.now(UTC).isoformat(),
        "sidecarPrefix": settings.osm_sidecar_prefix,
        "localId": f"osm-roads-{reading.region_id}",
    }
