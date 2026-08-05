"""CAMS weather ingestion: ADS extract → WeatherObserved → multi-target load."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract import extract_cams_weather_readings
from pipelines.nodes.load import load_weather_entity
from pipelines.nodes.transform import transform_cams_weather_reading


def get_cams_weather_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_cams_weather_readings,
        transform_cams_weather_reading,
        load_weather_entity,
    )
