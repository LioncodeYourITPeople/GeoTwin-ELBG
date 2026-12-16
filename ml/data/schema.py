"""Canonical column groups for the training dataset."""

from __future__ import annotations

KEY_COLUMNS: tuple[str, ...] = (
    "observed_at",
    "pilot_case",
    "longitude",
    "latitude",
    "municipality",
    "country_code",
)

POLLUTANT_COLUMNS: tuple[str, ...] = (
    "pm25",
    "pm10",
    "no2",
    "o3",
    "so2",
    "air_quality_index",
)

# Demographics used directly in rule-based risk labels (exclude from classifier).
VULNERABILITY_LABEL_COLUMNS: frozenset[str] = frozenset(
    ("eurostat_elderly_share", "eurostat_children_share"),
)


def is_pollutant_derived_feature(column: str) -> bool:
    """True for lag/rolling features derived from pollutant readings."""
    for base in POLLUTANT_COLUMNS:
        if column.startswith(f"{base}_lag_") or column.startswith(f"{base}_roll_"):
            return True
    return False

WEATHER_COLUMNS: tuple[str, ...] = (
    "temperature",
    "relative_humidity",
    "wind_speed",
)

SATELLITE_INDICATORS: tuple[str, ...] = ("ndvi", "no2", "aerosol", "lst")

PRIMARY_POLLUTANT_COLUMNS: tuple[str, ...] = ("pm25", "no2", "pm10", "o3")

TARGET_COLUMNS_DEFAULT: tuple[str, ...] = PRIMARY_POLLUTANT_COLUMNS

SEASONALITY_COLUMNS: tuple[str, ...] = (
    "hour_sin",
    "hour_cos",
    "day_of_year_sin",
    "day_of_year_cos",
    "month",
    "is_weekend",
)


def satellite_stat_columns(include_std: bool = True) -> tuple[str, ...]:
    columns: list[str] = []
    for indicator in SATELLITE_INDICATORS:
        columns.append(f"sat_{indicator}_mean")
        if include_std:
            columns.append(f"sat_{indicator}_std")
    return tuple(columns)


def lag_column_names(
    base_columns: tuple[str, ...],
    lag_steps: tuple[int, ...],
) -> tuple[str, ...]:
    return tuple(f"{col}_lag_{step}" for col in base_columns for step in lag_steps)


def rolling_column_names(
    base_columns: tuple[str, ...],
) -> tuple[str, ...]:
    names: list[str] = []
    for col in base_columns:
        names.append(f"{col}_roll_mean")
        names.append(f"{col}_roll_std")
    return tuple(names)
