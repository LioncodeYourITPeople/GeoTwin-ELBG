"""Temporal and spatial alignment of multi-source training data."""

from __future__ import annotations

import logging

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from sources.cams.pilot import PILOT_SITES
from sources.pilot_regions import PILOT_REGIONS

from ml.data.config import DatasetBuildConfig
from ml.data.schema import POLLUTANT_COLUMNS, WEATHER_COLUMNS

logger = logging.getLogger(__name__)

PILOT_METADATA: dict[str, dict[str, str | float]] = {
    region.region_id: {
        "municipality": region.municipality,
        "country_code": region.country_code.value,
    }
    for region in PILOT_REGIONS
}

for site in PILOT_SITES:
    pilot = site.site_id.replace("-aq-001", "")
    PILOT_METADATA.setdefault(pilot, {})
    PILOT_METADATA[pilot].update(
        {
            "longitude": site.longitude,
            "latitude": site.latitude,
            "municipality": site.municipality,
        },
    )


def _resample_group(
    group: pd.DataFrame,
    *,
    freq: str,
    method: str,
    value_columns: list[str],
) -> pd.DataFrame:
    pilot_case = group["pilot_case"].iloc[0]
    indexed = group.set_index("observed_at")
    present = [col for col in value_columns if col in indexed.columns]
    if not present:
        return pd.DataFrame()

    resampled = indexed[present].resample(freq)
    if method == "last":
        reduced = resampled.last()
    else:
        counts = resampled.count()
        reduced = resampled.sum() / counts

    reduced = reduced.reset_index()
    reduced["pilot_case"] = pilot_case
    return reduced


def _build_time_index(
    pollution: pd.DataFrame,
    weather: pd.DataFrame,
    config: DatasetBuildConfig,
) -> pd.DataFrame:
    if not weather.empty:
        weather_cols = [col for col in WEATHER_COLUMNS if col in weather.columns]
        merged = pollution.merge(
            weather[["observed_at", "pilot_case", *weather_cols]],
            on=["observed_at", "pilot_case"],
            how="outer",
        )
    else:
        merged = pollution.copy()

    value_columns = [
        col
        for col in list(POLLUTANT_COLUMNS) + list(WEATHER_COLUMNS)
        if col in merged.columns
    ]

    parts: list[pd.DataFrame] = []
    for pilot_case, group in merged.groupby("pilot_case", sort=False):
        _ = pilot_case
        parts.append(
            _resample_group(
                group.sort_values("observed_at"),
                freq=config.freq,
                method=config.resample_method,
                value_columns=value_columns,
            ),
        )

    if not parts:
        return pd.DataFrame()

    aligned = pd.concat(parts, ignore_index=True)
    aligned = aligned.sort_values(["pilot_case", "observed_at"]).reset_index(drop=True)
    return aligned


def _enrich_spatial(frame: pd.DataFrame) -> gpd.GeoDataFrame:
    enriched = frame.copy()
    for pilot_case in enriched["pilot_case"].unique():
        meta = PILOT_METADATA.get(pilot_case, {})
        mask = enriched["pilot_case"] == pilot_case
        for key in ("longitude", "latitude", "municipality", "country_code"):
            if key not in enriched.columns:
                enriched[key] = pd.NA
            if key in meta:
                pilot_values = enriched.loc[mask, key]
                enriched.loc[mask, key] = pilot_values.mask(
                    pilot_values.isna(),
                    meta[key],
                )

    geometry = [
        Point(row.longitude, row.latitude)
        if pd.notna(row.longitude) and pd.notna(row.latitude)
        else None
        for row in enriched.itertuples()
    ]
    return gpd.GeoDataFrame(enriched, geometry=geometry, crs="EPSG:4326")


def _merge_static(frame: pd.DataFrame, static: pd.DataFrame) -> pd.DataFrame:
    if static.empty:
        return frame
    return frame.merge(static, on="pilot_case", how="left", suffixes=("", "_static"))


def _merge_satellite(frame: pd.DataFrame, satellite: pd.DataFrame) -> pd.DataFrame:
    if satellite.empty:
        return frame

    parts: list[pd.DataFrame] = []
    for pilot_case, group in frame.groupby("pilot_case", sort=False):
        sat_group = satellite[satellite["pilot_case"] == pilot_case].sort_values(
            "observed_at",
        )
        if sat_group.empty:
            parts.append(group)
            continue
        sat_values = sat_group.drop(columns=["pilot_case"], errors="ignore")
        merged = pd.merge_asof(
            group.sort_values("observed_at"),
            sat_values.sort_values("observed_at"),
            on="observed_at",
            direction="backward",
        )
        parts.append(merged)

    return pd.concat(parts, ignore_index=True)


def align_sources(
    pollution: pd.DataFrame,
    weather: pd.DataFrame,
    satellite: pd.DataFrame,
    osm: pd.DataFrame,
    eurostat: pd.DataFrame,
    config: DatasetBuildConfig,
) -> pd.DataFrame:
    """Resample, enrich spatially, and merge all sources on (observed_at, pilot_case)."""
    if pollution.empty and weather.empty:
        return pd.DataFrame()

    base = pollution if not pollution.empty else weather
    aligned = _build_time_index(base, weather, config)
    if aligned.empty:
        return aligned

    aligned = pd.DataFrame(_enrich_spatial(aligned))
    if "geometry" in aligned.columns:
        aligned = aligned.drop(columns=["geometry"])

    aligned = _merge_static(aligned, osm)
    aligned = _merge_static(aligned, eurostat)
    aligned = _merge_satellite(aligned, satellite)

    mask = aligned["pilot_case"].isin(config.pilot_cases)
    aligned = aligned.loc[mask].reset_index(drop=True)
    return aligned
