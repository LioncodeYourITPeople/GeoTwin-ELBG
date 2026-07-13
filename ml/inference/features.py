"""Live feature assembly for production inference."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from ml.data.align import align_sources
from ml.data.clean import clean_frame
from ml.data.config import DatasetBuildConfig
from ml.data.features import engineer_features
from ml.data.load_sources import load_all_sources
from ml.data.async_bridge import run_async
from ml.inference.config import InferenceConfig
from ml.inference.errors import InsufficientDataError
from ml.prediction.config import LstmConfig
from ml.prediction.sequences import SequenceBatch

logger = logging.getLogger(__name__)


def _training_fill_values(dataset_dir: Path) -> pd.Series:
    """Median feature values from the training split for missing-column imputation."""
    dataset_dir = Path(dataset_dir)
    train_path = dataset_dir / "train.parquet"
    manifest_path = dataset_dir / "dataset_manifest.json"
    if not train_path.is_file() or not manifest_path.is_file():
        return pd.Series(dtype=float)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    feature_columns = manifest.get("feature_columns", [])
    train = pd.read_parquet(train_path)
    columns = [column for column in feature_columns if column in train.columns]
    if not columns:
        return pd.Series(dtype=float)
    return train[columns].median(numeric_only=True)


def align_inference_columns(
    frame: pd.DataFrame,
    feature_columns: tuple[str, ...],
    *,
    fill_values: pd.Series | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """Ensure all training feature columns exist before model inference."""
    if frame.empty or not feature_columns:
        return frame, []

    aligned = frame.copy()
    warnings: list[str] = []
    missing = [column for column in feature_columns if column not in aligned.columns]
    if not missing:
        return aligned, warnings

    fills = fill_values if fill_values is not None else pd.Series(dtype=float)
    for column in missing:
        if column in fills.index and pd.notna(fills[column]):
            value = float(fills[column])
        else:
            value = 0.0
        aligned[column] = np.float64(value)
        message = f"Filled missing inference column '{column}' with {value}"
        warnings.append(message)
        logger.warning(message)

    return aligned, warnings


def build_inference_windows(
    frame: pd.DataFrame,
    *,
    feature_columns: tuple[str, ...],
    config: LstmConfig,
    diagnostics: list[str] | None = None,
) -> SequenceBatch:
    """Build the latest lookback window per pilot_case for inference."""
    if frame.empty:
        return SequenceBatch(
            features=np.empty((0, config.lookback_steps, len(feature_columns)), dtype=np.float32),
            targets=np.empty((0, config.forecast_steps, 0), dtype=np.float32),
            pilot_cases=(),
            observed_at=(),
        )

    missing = [col for col in feature_columns if col not in frame.columns]
    if missing:
        raise ValueError(f"Missing feature columns for inference: {missing}")

    feature_arrays: list[np.ndarray] = []
    pilots: list[str] = []
    timestamps: list[pd.Timestamp] = []
    skip_reasons: list[str] = []

    for _, group in frame.groupby("pilot_case", sort=False):
        group = group.sort_values("observed_at").reset_index(drop=True)
        pilot_case = str(group["pilot_case"].iloc[0])
        if len(group) < config.lookback_steps:
            reason = (
                f"{pilot_case}: only {len(group)} aligned rows "
                f"(need {config.lookback_steps} for LSTM lookback)"
            )
            skip_reasons.append(reason)
            logger.warning("Skipping pilot_case=%s: need %s rows, got %s", pilot_case, config.lookback_steps, len(group))
            continue

        feature_values = group[list(feature_columns)].to_numpy(dtype=np.float32)
        observed_at = pd.to_datetime(group["observed_at"], utc=True)

        start_idx = len(group) - config.lookback_steps
        x_window = feature_values[start_idx:]

        nan_ratio = float(np.isnan(x_window).mean())
        if nan_ratio > config.feature_nan_threshold:
            reason = (
                f"{pilot_case}: {nan_ratio:.0%} missing features in lookback window "
                f"(limit {config.feature_nan_threshold:.0%})"
            )
            skip_reasons.append(reason)
            logger.warning(
                "Skipping pilot_case=%s: feature NaN ratio %.2f exceeds threshold",
                pilot_case,
                nan_ratio,
            )
            continue

        x_filled = np.nan_to_num(x_window, nan=0.0)
        feature_arrays.append(x_filled)
        pilots.append(pilot_case)
        timestamps.append(observed_at.iloc[-1])

    if not feature_arrays and skip_reasons:
        logger.warning(
            "Could not build inference windows: %s",
            "; ".join(skip_reasons),
        )
        if diagnostics is not None:
            diagnostics.extend(skip_reasons)

    if not feature_arrays:
        return SequenceBatch(
            features=np.empty((0, config.lookback_steps, len(feature_columns)), dtype=np.float32),
            targets=np.empty((0, config.forecast_steps, 0), dtype=np.float32),
            pilot_cases=(),
            observed_at=(),
        )

    return SequenceBatch(
        features=np.stack(feature_arrays, axis=0),
        targets=np.empty((len(feature_arrays), config.forecast_steps, 0), dtype=np.float32),
        pilot_cases=tuple(pilots),
        observed_at=tuple(timestamps),
    )


def scale_features(
    frame: pd.DataFrame,
    feature_columns: tuple[str, ...],
    scaler: StandardScaler,
) -> pd.DataFrame:
    """Apply the training scaler to feature columns in-place."""
    scaled = frame.copy()
    present = [col for col in feature_columns if col in scaled.columns]
    if not present:
        return scaled
    float_block = scaled[present].apply(pd.to_numeric, errors="coerce").astype(np.float64)
    float_block[:] = scaler.transform(float_block)
    for column in present:
        scaled[column] = float_block[column].to_numpy()
    return scaled


async def _load_featured_frame(config: InferenceConfig) -> pd.DataFrame:
    build_config = config.dataset_build_config()
    sources = await load_all_sources(build_config)
    if sources.pollution.empty:
        raise InsufficientDataError("No air-quality observations available for inference")

    aligned = align_sources(
        sources.pollution,
        sources.weather,
        sources.satellite,
        sources.osm,
        sources.eurostat,
        build_config,
    )
    if aligned.empty:
        raise InsufficientDataError("Alignment produced an empty inference frame")

    cleaned, _ = clean_frame(aligned, build_config)
    featured = engineer_features(cleaned, build_config)
    if featured.empty:
        raise InsufficientDataError("Feature engineering removed all inference rows")

    manifest_path = config.dataset_dir / "dataset_manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        feature_columns = tuple(manifest.get("feature_columns", ()))
        fill_values = _training_fill_values(config.dataset_dir)
        featured, _ = align_inference_columns(
            featured,
            feature_columns,
            fill_values=fill_values,
        )

    return featured


def build_inference_frame(config: InferenceConfig) -> pd.DataFrame:
    """Load, align, clean, and engineer features for live inference."""
    return run_async(_load_featured_frame(config))


def pilot_row_counts(frame: pd.DataFrame) -> dict[str, int]:
    if frame.empty or "pilot_case" not in frame.columns:
        return {}
    return {str(pilot): int(count) for pilot, count in frame.groupby("pilot_case").size().items()}


def has_sufficient_lookback(
    frame: pd.DataFrame,
    pilot_cases: tuple[str, ...],
    lookback_steps: int,
) -> bool:
    counts = pilot_row_counts(frame)
    return bool(pilot_cases) and all(
        counts.get(pilot, 0) >= lookback_steps for pilot in pilot_cases
    )


def load_dataset_history_frame(
    config: InferenceConfig,
    *,
    min_rows_per_pilot: int = 0,
) -> tuple[pd.DataFrame, list[str]]:
    """Load recent featured rows from the exported training dataset."""
    warnings: list[str] = []
    dataset_dir = Path(config.dataset_dir)
    parts: list[pd.DataFrame] = []
    for filename in ("train.parquet", "val.parquet", "test.parquet"):
        path = dataset_dir / filename
        if path.is_file():
            parts.append(pd.read_parquet(path))

    if not parts:
        return pd.DataFrame(), warnings

    combined = pd.concat(parts, ignore_index=True)
    if "pilot_case" not in combined.columns:
        return pd.DataFrame(), warnings

    combined = combined[combined["pilot_case"].isin(config.pilot_cases)].copy()
    if combined.empty or "observed_at" not in combined.columns:
        return combined, warnings

    combined["observed_at"] = pd.to_datetime(combined["observed_at"], utc=True)
    trimmed_parts: list[pd.DataFrame] = []
    for pilot_case, group in combined.groupby("pilot_case", sort=False):
        group = group.sort_values("observed_at")
        selected = group
        window_count = len(group)
        if config.history_days > 0:
            max_ts = group["observed_at"].max()
            start = max_ts - timedelta(days=config.history_days)
            selected = group[group["observed_at"] >= start]
            window_count = len(selected)
        if min_rows_per_pilot > 0 and len(selected) < min_rows_per_pilot:
            if len(group) >= min_rows_per_pilot:
                if window_count < min_rows_per_pilot:
                    warnings.append(
                        f"{pilot_case}: expanded dataset history from {window_count} to "
                        f"{min_rows_per_pilot} rows for LSTM lookback.",
                    )
                selected = group.tail(min_rows_per_pilot)
            else:
                selected = group
        trimmed_parts.append(selected)

    if not trimmed_parts:
        return pd.DataFrame(), warnings

    return (
        pd.concat(trimmed_parts, ignore_index=True)
        .sort_values(["pilot_case", "observed_at"])
        .drop_duplicates(subset=["pilot_case", "observed_at"], keep="last")
        .reset_index(drop=True),
        warnings,
    )


def build_scenario_inference_frame(
    config: InferenceConfig,
    *,
    lookback_steps: int,
) -> tuple[pd.DataFrame, list[str]]:
    """Load features for what-if simulation, preferring dataset history when live data is sparse."""
    warnings: list[str] = []
    dataset_frame, dataset_warnings = load_dataset_history_frame(
        config,
        min_rows_per_pilot=lookback_steps,
    )
    warnings.extend(dataset_warnings)

    try:
        live_frame = build_inference_frame(config)
    except InsufficientDataError as exc:
        live_frame = pd.DataFrame()
        if dataset_frame.empty:
            raise InsufficientDataError(
                "No live observations and no training dataset history for scenario simulation",
            ) from exc

    live_ok = has_sufficient_lookback(live_frame, config.pilot_cases, lookback_steps)
    dataset_ok = has_sufficient_lookback(dataset_frame, config.pilot_cases, lookback_steps)

    if live_ok:
        return live_frame, warnings

    if dataset_ok:
        counts = pilot_row_counts(dataset_frame)
        warnings.append(
            "Using training dataset history for scenario simulation "
            f"({', '.join(f'{pilot}={counts.get(pilot, 0)} rows' for pilot in config.pilot_cases)}).",
        )
        return dataset_frame, warnings

    counts = pilot_row_counts(dataset_frame) or pilot_row_counts(live_frame)
    details = "; ".join(
        f"{pilot}: {counts.get(pilot, 0)} rows (need {lookback_steps})"
        for pilot in config.pilot_cases
    )
    raise InsufficientDataError(
        "Insufficient history for scenario simulation — "
        f"{details}. Rebuild the training dataset or reduce the LSTM lookback window.",
    )


def latest_rows_per_pilot(frame: pd.DataFrame) -> pd.DataFrame:
    """Return the most recent row per pilot_case."""
    if frame.empty:
        return frame
    return (
        frame.sort_values(["pilot_case", "observed_at"])
        .groupby("pilot_case", sort=False)
        .tail(1)
        .reset_index(drop=True)
    )
