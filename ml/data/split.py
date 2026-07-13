"""Chronological train/validation/test splits and feature scaling."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sklearn.preprocessing import StandardScaler

from ml.data.config import DatasetBuildConfig
from ml.data.labels import LABEL_RAW_PREFIX
from ml.data.schema import KEY_COLUMNS


@dataclass(frozen=True, slots=True)
class SplitFrames:
    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame
    feature_columns: tuple[str, ...]
    scaler: StandardScaler


def _split_group(
    group: pd.DataFrame,
    config: DatasetBuildConfig,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    group = group.sort_values("observed_at")
    n = len(group)
    if n == 0:
        empty = group.iloc[0:0]
        return empty, empty, empty

    train_end = max(1, int(n * config.train_ratio))
    val_end = max(train_end + 1, int(n * (config.train_ratio + config.val_ratio)))
    val_end = min(val_end, n - 1) if n > 1 else train_end

    train = group.iloc[:train_end]
    val = group.iloc[train_end:val_end]
    test = group.iloc[val_end:]
    return train, val, test


def _feature_columns(
    frame: pd.DataFrame,
    train: pd.DataFrame,
    config: DatasetBuildConfig,
) -> list[str]:
    exclude = set(KEY_COLUMNS) | set(config.target_columns)
    return [
        col
        for col in frame.columns
        if col not in exclude
        and not col.startswith(LABEL_RAW_PREFIX)
        and pd.api.types.is_numeric_dtype(frame[col])
        and train[col].notna().any()
        and train[col].nunique(dropna=True) > 1
    ]


def split_and_scale(
    frame: pd.DataFrame,
    config: DatasetBuildConfig,
) -> SplitFrames:
    """Split chronologically per pilot and fit StandardScaler on train features."""
    train_parts: list[pd.DataFrame] = []
    val_parts: list[pd.DataFrame] = []
    test_parts: list[pd.DataFrame] = []

    for _, group in frame.groupby("pilot_case", sort=False):
        train, val, test = _split_group(group, config)
        train_parts.append(train)
        val_parts.append(val)
        test_parts.append(test)

    train = pd.concat(train_parts, ignore_index=True)
    val = pd.concat(val_parts, ignore_index=True)
    test = pd.concat(test_parts, ignore_index=True)

    feature_columns = _feature_columns(frame, train, config)
    scaler = StandardScaler()
    if feature_columns and not train.empty:
        float_train = train[feature_columns].astype(float)
        scaler.fit(float_train)
        for split in (train, val, test):
            if split.empty:
                continue
            for column in feature_columns:
                split[column] = split[column].astype(float)
            split.loc[:, feature_columns] = scaler.transform(split[feature_columns].astype(float))

    return SplitFrames(
        train=train.copy(),
        val=val.copy(),
        test=test.copy(),
        feature_columns=tuple(feature_columns),
        scaler=scaler,
    )
