"""Unscaled label-source column snapshots for risk derivation."""

from __future__ import annotations

import pandas as pd

LABEL_RAW_PREFIX = "label_raw_"

# Columns copied before StandardScaler so rule-based risk labels use physical units.
LABEL_SOURCE_COLUMNS: tuple[str, ...] = (
    "pm25",
    "no2",
    "eurostat_elderly_share",
    "eurostat_children_share",
)


def label_raw_column(column: str) -> str:
    return f"{LABEL_RAW_PREFIX}{column}"


def snapshot_label_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Preserve unscaled label inputs alongside scaled feature columns."""
    if frame.empty:
        return frame

    snapshotted = frame.copy()
    for column in LABEL_SOURCE_COLUMNS:
        if column in snapshotted.columns:
            snapshotted[label_raw_column(column)] = snapshotted[column]
    return snapshotted


def has_label_raw_snapshots(frame: pd.DataFrame) -> bool:
    """Return True when at least one unscaled label snapshot column is present."""
    return any(label_raw_column(column) in frame.columns for column in LABEL_SOURCE_COLUMNS)
