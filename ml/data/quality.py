"""Output quality gates for training dataset builds."""

from __future__ import annotations

import pandas as pd

from ml.data.config import DatasetBuildConfig, QualityGates
from ml.data.schema import WEATHER_COLUMNS
from ml.data.split import SplitFrames
from ml.sensitivity.covariates import assess_frame_covariates


class QualityGateError(RuntimeError):
    """Raised when a dataset build fails quality validation."""


def weather_coverage(frame: pd.DataFrame) -> float:
    """Fraction of rows with all core meteorology columns present."""
    columns = [col for col in WEATHER_COLUMNS if col in frame.columns]
    if not columns or frame.empty:
        return 0.0
    return float(frame[columns].notna().all(axis=1).mean())


def validate_covariate_completeness(
    frame: pd.DataFrame,
    gates: QualityGates,
) -> list[str]:
    """Validate OSM / Sentinel columns required for sensitivity policy levers."""
    statuses = assess_frame_covariates(frame)
    missing = [status for status in statuses if not status.ready]
    if not missing:
        return []

    labels = ", ".join(status.label for status in missing)
    if gates.require_sensitivity_covariates:
        remediation = missing[0].remediation if missing else "Re-run ingestion pipelines."
        raise QualityGateError(
            f"Sensitivity covariates incomplete ({labels}). {remediation}",
        )

    return [
        f"Sensitivity covariates incomplete for {status.label} "
        f"(missing: {', '.join(status.columns_missing) or 'columns'}). "
        f"{status.remediation}"
        for status in missing
    ]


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

    warnings.extend(validate_covariate_completeness(frame, gates))

    return warnings


__all__ = [
    "QualityGateError",
    "validate_covariate_completeness",
    "validate_quality",
    "weather_coverage",
]
