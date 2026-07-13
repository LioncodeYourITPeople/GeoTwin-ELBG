"""Missing-value imputation and outlier handling."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from ml.data.config import DatasetBuildConfig
from ml.data.schema import POLLUTANT_COLUMNS, WEATHER_COLUMNS

SATELLITE_PREFIX = "sat_"
OSM_PREFIX = "osm_"
EUROSTAT_PREFIX = "eurostat_"


@dataclass
class CleanReport:
    imputed_counts: dict[str, int] = field(default_factory=dict)
    clipped_counts: dict[str, int] = field(default_factory=dict)


def _numeric_columns(frame: pd.DataFrame) -> list[str]:
    return [col for col in frame.columns if pd.api.types.is_numeric_dtype(frame[col])]


def _coerce_numeric_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return series
    return pd.to_numeric(series, errors="coerce")


def _interpolate_group(
    group: pd.DataFrame,
    columns: list[str],
    report: CleanReport,
) -> pd.DataFrame:
    for column in columns:
        if column not in group.columns:
            continue
        series = _coerce_numeric_series(group[column])
        missing_before = int(series.isna().sum())
        series = series.interpolate(method="linear", limit_direction="both")
        missing_after = int(series.isna().sum())
        group[column] = series
        report.imputed_counts[column] = report.imputed_counts.get(column, 0) + (
            missing_before - missing_after
        )
    return group


def _median_fill_group(
    group: pd.DataFrame,
    columns: list[str],
    report: CleanReport,
) -> pd.DataFrame:
    for column in columns:
        if column not in group.columns:
            continue
        series = _coerce_numeric_series(group[column])
        missing_before = int(series.isna().sum())
        if missing_before == 0:
            group[column] = series
            continue
        if series.notna().sum() == 0:
            group[column] = series
            continue
        median = series.median()
        if pd.isna(median):
            group[column] = series
            continue
        series = series.fillna(median)
        missing_after = int(series.isna().sum())
        group[column] = series
        report.imputed_counts[column] = report.imputed_counts.get(column, 0) + (
            missing_before - missing_after
        )
    return group


def _clip_outliers_group(
    group: pd.DataFrame,
    columns: list[str],
    multiplier: float,
    report: CleanReport,
) -> pd.DataFrame:
    for column in columns:
        if column not in group.columns:
            continue
        series = _coerce_numeric_series(group[column])
        if series.notna().sum() < 4:
            group[column] = series
            continue
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - multiplier * iqr
        upper = q3 + multiplier * iqr
        clipped = series.clip(lower=lower, upper=upper)
        changed = int((series != clipped).sum())
        report.clipped_counts[column] = report.clipped_counts.get(column, 0) + changed
        group[column] = clipped
    return group


def clean_frame(
    frame: pd.DataFrame,
    config: DatasetBuildConfig,
) -> tuple[pd.DataFrame, CleanReport]:
    """Impute missing values and clip outliers per pilot_case."""
    if frame.empty:
        return frame, CleanReport()

    report = CleanReport()
    pollutant_cols = [col for col in POLLUTANT_COLUMNS if col in frame.columns]
    weather_cols = [col for col in WEATHER_COLUMNS if col in frame.columns]
    satellite_cols = [col for col in frame.columns if col.startswith(SATELLITE_PREFIX)]
    static_cols = [
        col
        for col in frame.columns
        if col.startswith(OSM_PREFIX) or col.startswith(EUROSTAT_PREFIX)
    ]

    parts: list[pd.DataFrame] = []
    for _, group in frame.groupby("pilot_case", sort=False):
        group = group.sort_values("observed_at").copy()
        group = _interpolate_group(group, pollutant_cols, report)
        if weather_cols:
            group = _interpolate_group(group, weather_cols, report)
        group = _median_fill_group(group, satellite_cols, report)
        group = _median_fill_group(group, static_cols, report)
        numeric = _numeric_columns(group)
        group = _clip_outliers_group(
            group,
            numeric,
            config.iqr_multiplier,
            report,
        )
        parts.append(group)

    cleaned = pd.concat(parts, ignore_index=True)
    if config.drop_rows_without_weather and weather_cols:
        cleaned = cleaned.dropna(subset=weather_cols, how="any")

    return cleaned.reset_index(drop=True), report
