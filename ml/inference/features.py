"""Live feature assembly for production inference."""

from __future__ import annotations

import logging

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


def build_inference_windows(
    frame: pd.DataFrame,
    *,
    feature_columns: tuple[str, ...],
    config: LstmConfig,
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

    for _, group in frame.groupby("pilot_case", sort=False):
        group = group.sort_values("observed_at").reset_index(drop=True)
        if len(group) < config.lookback_steps:
            logger.warning(
                "Skipping pilot_case=%s: need %s rows, got %s",
                group["pilot_case"].iloc[0],
                config.lookback_steps,
                len(group),
            )
            continue

        pilot_case = str(group["pilot_case"].iloc[0])
        feature_values = group[list(feature_columns)].to_numpy(dtype=np.float32)
        observed_at = pd.to_datetime(group["observed_at"], utc=True)

        start_idx = len(group) - config.lookback_steps
        x_window = feature_values[start_idx:]

        nan_ratio = float(np.isnan(x_window).mean())
        if nan_ratio > config.feature_nan_threshold:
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
    scaled.loc[:, present] = scaler.transform(scaled[present].astype(float))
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
    return featured


def build_inference_frame(config: InferenceConfig) -> pd.DataFrame:
    """Load, align, clean, and engineer features for live inference."""
    return run_async(_load_featured_frame(config))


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
