"""Sliding-window sequence construction from tabular training data."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ml.prediction.config import LstmConfig


@dataclass(frozen=True, slots=True)
class SequenceBatch:
    """In-memory sequence tensors for a single data split."""

    features: np.ndarray
    targets: np.ndarray
    pilot_cases: tuple[str, ...]
    observed_at: tuple[pd.Timestamp, ...]

    @property
    def n_samples(self) -> int:
        return int(self.features.shape[0])

    @property
    def n_features(self) -> int:
        return int(self.features.shape[2])

    @property
    def n_targets(self) -> int:
        return int(self.targets.shape[2])


def _window_group(
    group: pd.DataFrame,
    *,
    feature_columns: tuple[str, ...],
    target_columns: tuple[str, ...],
    config: LstmConfig,
) -> tuple[list[np.ndarray], list[np.ndarray], list[str], list[pd.Timestamp]]:
    group = group.sort_values("observed_at").reset_index(drop=True)
    pilot_case = str(group["pilot_case"].iloc[0])
    total_steps = config.lookback_steps + config.forecast_steps

    feature_arrays: list[np.ndarray] = []
    target_arrays: list[np.ndarray] = []
    pilots: list[str] = []
    timestamps: list[pd.Timestamp] = []

    feature_values = group[list(feature_columns)].to_numpy(dtype=np.float32)
    target_values = group[list(target_columns)].to_numpy(dtype=np.float32)
    observed_at = pd.to_datetime(group["observed_at"], utc=True)

    for end_idx in range(config.lookback_steps, len(group) - config.forecast_steps + 1):
        start_idx = end_idx - config.lookback_steps
        forecast_end = end_idx + config.forecast_steps

        x_window = feature_values[start_idx:end_idx]
        y_window = target_values[end_idx:forecast_end]

        if np.isnan(y_window).any():
            continue

        nan_ratio = float(np.isnan(x_window).mean())
        if nan_ratio > config.feature_nan_threshold:
            continue

        x_filled = np.nan_to_num(x_window, nan=0.0)
        feature_arrays.append(x_filled)
        target_arrays.append(y_window)
        pilots.append(pilot_case)
        timestamps.append(observed_at.iloc[end_idx])

    return feature_arrays, target_arrays, pilots, timestamps


def build_sequences(
    frame: pd.DataFrame,
    *,
    feature_columns: tuple[str, ...],
    target_columns: tuple[str, ...],
    config: LstmConfig,
) -> SequenceBatch:
    """Build sliding windows per pilot_case without cross-pilot leakage."""
    if frame.empty:
        return SequenceBatch(
            features=np.empty((0, config.lookback_steps, len(feature_columns)), dtype=np.float32),
            targets=np.empty((0, config.forecast_steps, len(target_columns)), dtype=np.float32),
            pilot_cases=(),
            observed_at=(),
        )

    missing_features = [col for col in feature_columns if col not in frame.columns]
    missing_targets = [col for col in target_columns if col not in frame.columns]
    if missing_features:
        raise ValueError(f"Missing feature columns: {missing_features}")
    if missing_targets:
        raise ValueError(f"Missing target columns: {missing_targets}")

    all_features: list[np.ndarray] = []
    all_targets: list[np.ndarray] = []
    all_pilots: list[str] = []
    all_timestamps: list[pd.Timestamp] = []

    for _, group in frame.groupby("pilot_case", sort=False):
        if len(group) < config.lookback_steps + config.forecast_steps:
            continue
        features, targets, pilots, timestamps = _window_group(
            group,
            feature_columns=feature_columns,
            target_columns=target_columns,
            config=config,
        )
        all_features.extend(features)
        all_targets.extend(targets)
        all_pilots.extend(pilots)
        all_timestamps.extend(timestamps)

    if not all_features:
        return SequenceBatch(
            features=np.empty((0, config.lookback_steps, len(feature_columns)), dtype=np.float32),
            targets=np.empty((0, config.forecast_steps, len(target_columns)), dtype=np.float32),
            pilot_cases=(),
            observed_at=(),
        )

    return SequenceBatch(
        features=np.stack(all_features, axis=0),
        targets=np.stack(all_targets, axis=0),
        pilot_cases=tuple(all_pilots),
        observed_at=tuple(all_timestamps),
    )


def sequence_warnings(batch: SequenceBatch, config: LstmConfig, split: str) -> list[str]:
    warnings: list[str] = []
    if batch.n_samples == 0:
        warnings.append(f"{split}: no sequence windows could be built")
    elif split == "train" and batch.n_samples < config.min_train_windows:
        warnings.append(
            f"{split}: only {batch.n_samples} training windows "
            f"(recommended >= {config.min_train_windows})",
        )
    return warnings
