"""EEA pollutant measurement ingestion: extract → AirQualityObserved → Scorpio + Timescale."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract_eea_measurements import extract_eea_measurements
from pipelines.nodes.load import load_eea_entity
from pipelines.nodes.transform_eea_measurements import transform_eea_measurement


def get_eea_measurements_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_eea_measurements,
        transform_eea_measurement,
        load_eea_entity,
    )
