"""OSM road-network ingestion: Overpass extract → summary sidecar → Garage."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract_osm import extract_osm_road_networks
from pipelines.nodes.load_sidecars import load_osm_sidecar
from pipelines.nodes.transform_osm import transform_osm_road_network


def get_osm_roads_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_osm_road_networks,
        transform_osm_road_network,
        load_osm_sidecar,
    )
