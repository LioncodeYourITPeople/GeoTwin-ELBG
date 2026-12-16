"""Lag, rolling, and seasonality feature engineering."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.data.config import DatasetBuildConfig
from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS, SEASONALITY_COLUMNS


def _add_lags(
    group: pd.DataFrame,
    columns: list[str],
    lag_steps: tuple[int, ...],
) -> pd.DataFrame:
    for column in columns:
        if column not in group.columns:
            continue
        for step in lag_steps:
            group[f"{column}_lag_{step}"] = group[column].shift(step)
    return group


def _add_rolling(
    group: pd.DataFrame,
    columns: list[str],
    window: int,
) -> pd.DataFrame:
    for column in columns:
        if column not in group.columns or not group[column].notna().any():
            continue
        series = group[column]
        rolling = series.rolling(window=window, min_periods=1)
        counts = rolling.count()
        group[f"{column}_roll_mean"] = rolling.sum() / counts
        std_window = series.rolling(window=window, min_periods=2)
        std_counts = std_window.count()
        means = std_window.sum() / std_counts
        sq_means = (series.pow(2)).rolling(window=window, min_periods=2).sum() / std_counts
        variance = (sq_means - means.pow(2)).clip(lower=0)
        group[f"{column}_roll_std"] = np.sqrt(variance).fillna(0.0)
    return group


def _add_seasonality(group: pd.DataFrame) -> pd.DataFrame:
    timestamps = group["observed_at"]
    hour = timestamps.dt.hour + timestamps.dt.minute / 60.0
    day_of_year = timestamps.dt.dayofyear
    group["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
    group["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)
    group["day_of_year_sin"] = np.sin(2 * np.pi * day_of_year / 365.25)
    group["day_of_year_cos"] = np.cos(2 * np.pi * day_of_year / 365.25)
    group["month"] = timestamps.dt.month
    group["is_weekend"] = (timestamps.dt.dayofweek >= 5).astype(int)
    return group


def engineer_features(
    frame: pd.DataFrame,
    config: DatasetBuildConfig,
) -> pd.DataFrame:
    """Add lag, rolling, and cyclical time features per pilot_case."""
    if frame.empty:
        return frame

    lag_base = (*PRIMARY_POLLUTANT_COLUMNS, "temperature")
    lag_columns = [col for col in lag_base if col in frame.columns]
    rolling_columns = [col for col in lag_base if col in frame.columns]

    parts: list[pd.DataFrame] = []
    for _, group in frame.groupby("pilot_case", sort=False):
        group = group.sort_values("observed_at").copy()
        group = _add_lags(group, lag_columns, config.lag_steps)
        group = _add_rolling(group, rolling_columns, config.rolling_window_steps)
        group = _add_seasonality(group)
        parts.append(group)

    engineered = pd.concat(parts, ignore_index=True)
    engineered = engineered.sort_values(["pilot_case", "observed_at"]).reset_index(drop=True)

    if config.min_history_steps > 0:
        trimmed_parts: list[pd.DataFrame] = []
        for _, group in engineered.groupby("pilot_case", sort=False):
            trimmed_parts.append(group.iloc[config.min_history_steps :])
        engineered = pd.concat(trimmed_parts, ignore_index=True)

    _ = SEASONALITY_COLUMNS  # documented canonical seasonality set
    return engineered
