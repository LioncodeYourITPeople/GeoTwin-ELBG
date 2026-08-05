from pipelines.config import PipelineSettings, get_pipeline_settings
from pipelines.nodes.extract import CamsReading, extract_cams_readings
from pipelines.nodes.load import LoadResult, load_air_quality_entity
from pipelines.nodes.transform import transform_cams_reading

__all__ = [
    "CamsReading",
    "LoadResult",
    "PipelineSettings",
    "extract_cams_readings",
    "get_cams_air_quality_graph",
    "get_cams_demo_graph",
    "get_cams_weather_graph",
    "get_pipeline_settings",
    "get_sentinel_openeo_graph",
    "load_air_quality_entity",
    "transform_cams_reading",
]


def get_cams_air_quality_graph():
    from pipelines.graphs.cams_air_quality import get_cams_air_quality_graph as _get

    return _get()


def get_cams_demo_graph():
    from pipelines.graphs.cams_demo import get_cams_demo_graph as _get

    return _get()


def get_cams_weather_graph():
    from pipelines.graphs.cams_weather import get_cams_weather_graph as _get

    return _get()


def get_sentinel_openeo_graph():
    from pipelines.graphs.sentinel_openeo import get_sentinel_openeo_graph as _get

    return _get()
