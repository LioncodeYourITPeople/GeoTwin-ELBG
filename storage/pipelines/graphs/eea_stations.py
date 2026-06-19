"""EEA reference station ingestion: extract → PointOfInterest → Scorpio + TimescaleDB."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract_eea import extract_eea_stations
from pipelines.nodes.load import load_eea_entity
from pipelines.nodes.transform_eea import transform_eea_station


def get_eea_stations_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_eea_stations,
        transform_eea_station,
        load_eea_entity,
    )
