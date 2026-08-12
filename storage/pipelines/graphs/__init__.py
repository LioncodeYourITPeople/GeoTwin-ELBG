from pipelines.graphs.cams_air_quality import get_cams_air_quality_graph
from pipelines.graphs.cams_demo import get_cams_demo_graph
from pipelines.graphs.cams_weather import get_cams_weather_graph
from pipelines.graphs.eea_measurements import get_eea_measurements_graph
from pipelines.graphs.eea_stations import get_eea_stations_graph
from pipelines.graphs.eurostat_context import get_eurostat_context_graph
from pipelines.graphs.osm_roads import get_osm_roads_graph
from pipelines.graphs.sentinel_catalog import get_sentinel_catalog_graph
from pipelines.graphs.sentinel_openeo import get_sentinel_openeo_graph

__all__ = [
    "get_cams_air_quality_graph",
    "get_cams_demo_graph",
    "get_cams_weather_graph",
    "get_eea_measurements_graph",
    "get_eea_stations_graph",
    "get_eurostat_context_graph",
    "get_osm_roads_graph",
    "get_sentinel_catalog_graph",
    "get_sentinel_openeo_graph",
]
