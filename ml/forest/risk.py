"""Health risk level definitions and rule-based label derivation.

Labels are WHO/EU-inspired pollutant threshold rules with optional demographic
boosts — not clinical health outcomes. Rows with all primary pollutants missing
do not receive a label.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

import numpy as np
import pandas as pd

from ml.data.labels import LABEL_RAW_PREFIX, label_raw_column
from ml.data.schema import (
    POLLUTANT_COLUMNS,
    VULNERABILITY_LABEL_COLUMNS,
    is_pollutant_derived_feature,
)

RISK_LEVEL_NAMES: tuple[str, ...] = ("low", "moderate", "high")


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2


@dataclass(frozen=True, slots=True)
class RiskThresholds:
    """WHO/EU-inspired 24h exposure bands (μg/m³)."""

    pm25_low: float = 15.0
    pm25_moderate: float = 35.0
    no2_low: float = 25.0
    no2_moderate: float = 50.0
    pm10_low: float = 30.0
    pm10_moderate: float = 50.0
    o3_low: float = 60.0
    o3_moderate: float = 100.0


@dataclass(frozen=True, slots=True)
class VulnerabilityWeights:
    """Demographic boost thresholds for vulnerable populations."""

    elderly_column: str = "eurostat_elderly_share"
    children_column: str = "eurostat_children_share"
    elderly_threshold: float = 0.20
    children_threshold: float = 0.18
    boost_steps: int = 1


@dataclass(frozen=True, slots=True)
class RiskLabelConfig:
    thresholds: RiskThresholds = RiskThresholds()
    vulnerability: VulnerabilityWeights = VulnerabilityWeights()


POLLUTANT_FEATURE_COLUMNS: frozenset[str] = frozenset(POLLUTANT_COLUMNS)


def risk_level_name(level: RiskLevel | int) -> str:
    return RISK_LEVEL_NAMES[int(level)]


def _is_missing(value: float | None) -> bool:
    if value is None:
        return True
    try:
        return bool(np.isnan(value))
    except (TypeError, ValueError):
        return False


def _pollutant_tier(
    value: float | None,
    *,
    low: float,
    moderate: float,
) -> RiskLevel | None:
    if _is_missing(value):
        return None
    assert value is not None
    if value >= moderate:
        return RiskLevel.HIGH
    if value >= low:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _primary_pollutant_tiers(
    cfg: RiskThresholds,
    *,
    pm25: float | None,
    no2: float | None,
    pm10: float | None,
    o3: float | None,
) -> list[RiskLevel]:
    return [
        tier
        for tier in (
            _pollutant_tier(pm25, low=cfg.pm25_low, moderate=cfg.pm25_moderate),
            _pollutant_tier(no2, low=cfg.no2_low, moderate=cfg.no2_moderate),
            _pollutant_tier(pm10, low=cfg.pm10_low, moderate=cfg.pm10_moderate),
            _pollutant_tier(o3, low=cfg.o3_low, moderate=cfg.o3_moderate),
        )
        if tier is not None
    ]


def pollution_risk_index(
    pm25: float | None = None,
    no2: float | None = None,
    *,
    pm10: float | None = None,
    o3: float | None = None,
    thresholds: RiskThresholds | None = None,
) -> RiskLevel | None:
    """Return the worst primary pollutant tier, or None when all are missing."""
    cfg = thresholds or RiskThresholds()
    tiers = _primary_pollutant_tiers(
        cfg,
        pm25=pm25,
        no2=no2,
        pm10=pm10,
        o3=o3,
    )
    if not tiers:
        return None
    return RiskLevel(max(tiers))


def pollutant_moderate_threshold(pollutant: str, *, thresholds: RiskThresholds) -> float:
    """Moderate-tier upper bound used for alert threshold reporting."""
    key = f"{pollutant}_moderate"
    if not hasattr(thresholds, key):
        raise ValueError(f"Unknown pollutant for thresholds: {pollutant}")
    return float(getattr(thresholds, key))


def pollutant_tier_for_value(
    pollutant: str,
    value: float | None,
    *,
    thresholds: RiskThresholds | None = None,
) -> RiskLevel | None:
    """Tier for a single primary pollutant reading."""
    cfg = thresholds or RiskThresholds()
    low_key = f"{pollutant}_low"
    moderate_key = f"{pollutant}_moderate"
    if not hasattr(cfg, low_key):
        return None
    return _pollutant_tier(
        value,
        low=float(getattr(cfg, low_key)),
        moderate=float(getattr(cfg, moderate_key)),
    )


def _column_value(row: pd.Series, column: str) -> float | None:
    raw_column = label_raw_column(column)
    if raw_column in row.index:
        value = row[raw_column]
    elif column in row.index:
        value = row[column]
    else:
        return None
    if pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _vulnerable_population_boost(
    row: pd.Series,
    *,
    vulnerability: VulnerabilityWeights,
) -> int:
    boost = 0
    elderly = _column_value(row, vulnerability.elderly_column)
    children = _column_value(row, vulnerability.children_column)
    if elderly is not None and elderly >= vulnerability.elderly_threshold:
        boost += vulnerability.boost_steps
    if children is not None and children >= vulnerability.children_threshold:
        boost += vulnerability.boost_steps
    return boost


def apply_vulnerability_adjustment(
    base_level: RiskLevel | int,
    row: pd.Series,
    *,
    vulnerability: VulnerabilityWeights | None = None,
) -> RiskLevel:
    """Upgrade risk tier when vulnerable population shares exceed thresholds."""
    cfg = vulnerability or VulnerabilityWeights()
    adjusted = int(base_level) + _vulnerable_population_boost(row, vulnerability=cfg)
    return RiskLevel(min(adjusted, int(RiskLevel.HIGH)))


def derive_risk_level(
    row: pd.Series,
    *,
    config: RiskLabelConfig | None = None,
) -> RiskLevel | None:
    """Derive a risk level, or None when all primary pollutants are missing."""
    cfg = config or RiskLabelConfig()
    base = pollution_risk_index(
        _column_value(row, "pm25"),
        _column_value(row, "no2"),
        pm10=_column_value(row, "pm10"),
        o3=_column_value(row, "o3"),
        thresholds=cfg.thresholds,
    )
    if base is None:
        return None
    return apply_vulnerability_adjustment(
        base,
        row,
        vulnerability=cfg.vulnerability,
    )


def derive_risk_labels(
    frame: pd.DataFrame,
    *,
    config: RiskLabelConfig | None = None,
) -> pd.Series:
    """Return nullable integer risk labels (0/1/2); NaN when pollutants are missing."""
    if frame.empty:
        return pd.Series(dtype="Int64")

    values: list[int | pd.NA] = []
    for _, row in frame.iterrows():
        level = derive_risk_level(row, config=config)
        values.append(int(level) if level is not None else pd.NA)
    return pd.Series(values, index=frame.index, dtype="Int64")


def classifier_feature_columns(feature_columns: tuple[str, ...]) -> tuple[str, ...]:
    """Exclude label-leaking pollutant, demographic, and lag/rolling columns."""
    excluded = POLLUTANT_FEATURE_COLUMNS | VULNERABILITY_LABEL_COLUMNS
    return tuple(
        col
        for col in feature_columns
        if col not in excluded
        and not col.startswith(LABEL_RAW_PREFIX)
        and not is_pollutant_derived_feature(col)
    )


def label_distribution(labels: pd.Series) -> dict[str, int]:
    counts = labels.dropna().astype(int).value_counts().to_dict()
    return {
        risk_level_name(level): int(counts.get(level, 0))
        for level in range(len(RISK_LEVEL_NAMES))
    }
