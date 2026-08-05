"""CAMS air-quality ingestion: ADS extract → AirQualityObserved → multi-target load."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract import extract_cams_readings
from pipelines.nodes.load import load_air_quality_entity
from pipelines.nodes.transform import transform_cams_reading


def get_cams_air_quality_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_cams_readings,
        transform_cams_reading,
        load_air_quality_entity,
    )
