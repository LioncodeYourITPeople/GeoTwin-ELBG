"""Output quality gates for training dataset builds."""

from __future__ import annotations

import pandas as pd

from ml.data.config import DatasetBuildConfig, QualityGates
from ml.data.schema import WEATHER_COLUMNS
from ml.data.split import SplitFrames


class QualityGateError(RuntimeError):
    """Raised when a dataset build fails quality validation."""


def weather_coverage(frame: pd.DataFrame) -> float:
    """Fraction of rows with all core meteorology columns present."""
    columns = [col for col in WEATHER_COLUMNS if col in frame.columns]
    if not columns or frame.empty:
        return 0.0
    return float(frame[columns].notna().all(axis=1).mean())


def validate_quality(
    frame: pd.DataFrame,
    splits: SplitFrames,
    config: DatasetBuildConfig,
) -> list[str]:
    """Validate row counts and feature coverage; return warnings or raise."""
    gates = config.quality_gates
    warnings: list[str] = []

    if len(splits.train) < gates.min_train_rows:
        raise QualityGateError(
            f"Training split has {len(splits.train)} rows; "
            f"minimum is {gates.min_train_rows}",
        )

    if len(splits.val) < gates.min_val_rows:
        raise QualityGateError(
            f"Validation split has {len(splits.val)} rows; "
            f"minimum is {gates.min_val_rows}",
        )

    missing_features = [
        col
        for col in config.target_columns
        if col not in splits.feature_columns and col in frame.columns
    ]
    if missing_features:
        warnings.append(
            "Target columns present in frame but excluded from features: "
            + ", ".join(missing_features),
        )

    coverage = weather_coverage(frame)
    if gates.require_weather_columns:
        present = [col for col in WEATHER_COLUMNS if col in frame.columns]
        if len(present) < len(WEATHER_COLUMNS):
            raise QualityGateError(
                "Weather columns required but missing from aligned dataset",
            )

    if gates.min_weather_coverage > 0 and coverage < gates.min_weather_coverage:
        raise QualityGateError(
            f"Weather coverage {coverage:.1%} is below minimum "
            f"{gates.min_weather_coverage:.1%}",
        )

    if coverage > 0 and coverage < 1.0:
        warnings.append(f"Weather coverage is {coverage:.1%}")

    return warnings


__all__ = ["QualityGateError", "validate_quality", "weather_coverage"]
