"""Async orchestration for multi-source dataset loading."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import pandas as pd

from ml.data.config import DatasetBuildConfig
from ml.data.sources.air_quality import load_air_quality_async
from ml.data.sources.satellite import load_satellite_layers_async
from ml.data.sources.static import load_osm_features_async
from ml.data.sources.statistics import load_eurostat_features_async
from ml.data.sources.weather import load_meteorology_async


@dataclass(frozen=True, slots=True)
class SourceFrames:
    pollution: pd.DataFrame
    weather: pd.DataFrame
    satellite: pd.DataFrame
    osm: pd.DataFrame
    eurostat: pd.DataFrame
    warnings: tuple[str, ...]
    source_row_counts: dict[str, int]


async def load_all_sources(config: DatasetBuildConfig) -> SourceFrames:
    """Load all training sources in a single event loop."""
    warnings: list[str] = []

    pollution, aq_warnings = await load_air_quality_async(config)
    warnings.extend(aq_warnings)

    weather, met_warnings = await load_meteorology_async(pollution, config)
    warnings.extend(met_warnings)

    (satellite, sat_warnings), (osm, osm_warnings), (eurostat, euro_warnings) = (
        await asyncio.gather(
            load_satellite_layers_async(config),
            load_osm_features_async(config),
            load_eurostat_features_async(config),
        )
    )
    warnings.extend(sat_warnings)
    warnings.extend(osm_warnings)
    warnings.extend(euro_warnings)

    return SourceFrames(
        pollution=pollution,
        weather=weather,
        satellite=satellite,
        osm=osm,
        eurostat=eurostat,
        warnings=tuple(warnings),
        source_row_counts={
            "air_quality": len(pollution),
            "meteorology": len(weather),
            "satellite": len(satellite),
            "osm": len(osm),
            "eurostat": len(eurostat),
        },
    )
