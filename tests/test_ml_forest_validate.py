"""Tests for label snapshot columns and training validation."""

from __future__ import annotations

import pandas as pd
import pytest

from ml.data.labels import has_label_raw_snapshots, snapshot_label_columns
from ml.forest.risk import derive_risk_labels
from ml.forest.validate import check_training_quality, pilot_case_baseline_accuracy

pytest.importorskip("sklearn")


def test_snapshot_label_columns_preserves_unscaled_values() -> None:
    frame = pd.DataFrame(
        {
            "pm25": [12.0, 40.0],
            "no2": [8.0, 55.0],
            "eurostat_elderly_share": [0.10, 0.25],
            "eurostat_children_share": [0.12, 0.10],
        },
    )
    snapshotted = snapshot_label_columns(frame)
    assert has_label_raw_snapshots(snapshotted)
    assert snapshotted["label_raw_pm25"].tolist() == [12.0, 40.0]
    assert snapshotted["pm25"].tolist() == [12.0, 40.0]


def test_derive_risk_labels_ignores_scaled_columns_when_raw_present() -> None:
    frame = pd.DataFrame(
        {
            "pm25": [0.0],
            "label_raw_pm25": [20.0],
            "no2": [0.0],
            "label_raw_no2": [10.0],
            "eurostat_elderly_share": [1.0],
            "label_raw_eurostat_elderly_share": [0.10],
            "eurostat_children_share": [-1.0],
            "label_raw_eurostat_children_share": [0.10],
        },
    )
    assert derive_risk_labels(frame).iloc[0] == 1


def test_check_training_quality_warns_on_missing_snapshots() -> None:
    frame = pd.DataFrame({"pm25": [10.0, 40.0], "no2": [10.0, 10.0]})
    labels = derive_risk_labels(frame)
    warnings = check_training_quality(frame, labels)
    assert any("label_raw" in message for message in warnings)


def test_check_training_quality_warns_on_pilot_case_memorization() -> None:
    frame = pd.DataFrame(
        {
            "pilot_case": ["nestos", "nestos", "sandanski", "sandanski"],
            "pm25": [10.0, 10.0, 40.0, 40.0],
            "no2": [10.0, 10.0, 10.0, 10.0],
            "label_raw_pm25": [10.0, 10.0, 40.0, 40.0],
            "label_raw_no2": [10.0, 10.0, 10.0, 10.0],
            "label_raw_eurostat_elderly_share": [0.10, 0.10, 0.10, 0.10],
            "label_raw_eurostat_children_share": [0.10, 0.10, 0.10, 0.10],
        },
    )
    labels = derive_risk_labels(frame)
    assert pilot_case_baseline_accuracy(frame, labels) == 1.0
    warnings = check_training_quality(frame, labels)
    assert any("pilot_case" in message for message in warnings)
