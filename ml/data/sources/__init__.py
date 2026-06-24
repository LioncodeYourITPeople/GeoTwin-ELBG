"""Data source readers for the ML training dataset pipeline."""

from ml.data.sources.air_quality import load_air_quality
from ml.data.sources.statistics import load_eurostat_features
from ml.data.sources.static import load_osm_features
from ml.data.sources.satellite import load_satellite_layers
from ml.data.sources.weather import load_meteorology

__all__ = [
    "load_air_quality",
    "load_eurostat_features",
    "load_meteorology",
    "load_osm_features",
    "load_satellite_layers",
]
