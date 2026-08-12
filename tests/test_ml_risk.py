"""Tests for health risk label derivation."""

from __future__ import annotations

import pandas as pd
import pytest

from ml.forest.risk import (
    RiskLabelConfig,
    RiskLevel,
    RiskThresholds,
    VulnerabilityWeights,
    apply_vulnerability_adjustment,
    classifier_feature_columns,
    derive_risk_labels,
    pollution_risk_index,
)

pytest.importorskip("sklearn")


def test_pollution_risk_index_uses_worst_pollutant() -> None:
    assert pollution_risk_index(10.0, 10.0) == RiskLevel.LOW
    assert pollution_risk_index(20.0, 10.0) == RiskLevel.MODERATE
    assert pollution_risk_index(10.0, 30.0) == RiskLevel.MODERATE
    assert pollution_risk_index(40.0, 10.0) == RiskLevel.HIGH
    assert pollution_risk_index(10.0, 55.0) == RiskLevel.HIGH


def test_pollution_risk_index_handles_missing_values() -> None:
    assert pollution_risk_index(None, None) is None
    assert pollution_risk_index(float("nan"), float("nan")) is None
    assert pollution_risk_index(float("nan"), 60.0) == RiskLevel.HIGH
    assert pollution_risk_index(40.0, None) == RiskLevel.HIGH


def test_derive_risk_labels_null_when_both_pollutants_missing() -> None:
    frame = pd.DataFrame(
        {
            "pm25": [float("nan"), 10.0],
            "no2": [float("nan"), 10.0],
            "eurostat_elderly_share": [0.30, 0.10],
        },
    )
    labels = derive_risk_labels(frame)
    assert pd.isna(labels.iloc[0])
    assert labels.iloc[1] == 0


def test_vulnerability_adjustment_boosts_high_risk_populations() -> None:
    row = pd.Series(
        {
            "eurostat_elderly_share": 0.25,
            "eurostat_children_share": 0.10,
        },
    )
    adjusted = apply_vulnerability_adjustment(RiskLevel.LOW, row)
    assert adjusted == RiskLevel.MODERATE

    boosted_twice = apply_vulnerability_adjustment(
        RiskLevel.MODERATE,
        pd.Series(
            {
                "eurostat_elderly_share": 0.30,
                "eurostat_children_share": 0.25,
            },
        ),
    )
    assert boosted_twice == RiskLevel.HIGH


def test_vulnerability_adjustment_caps_at_high() -> None:
    row = pd.Series(
        {
            "eurostat_elderly_share": 0.40,
            "eurostat_children_share": 0.40,
        },
    )
    adjusted = apply_vulnerability_adjustment(RiskLevel.HIGH, row)
    assert adjusted == RiskLevel.HIGH


def test_derive_risk_labels_on_frame() -> None:
    frame = pd.DataFrame(
        {
            "pm25": [10.0, 20.0, 40.0],
            "no2": [10.0, 10.0, 10.0],
            "eurostat_elderly_share": [0.10, 0.10, 0.10],
        },
    )
    labels = derive_risk_labels(frame)
    assert labels.tolist() == [0, 1, 2]


def test_classifier_feature_columns_exclude_pollutants() -> None:
    features = (
        "pm25",
        "no2",
        "pm25_lag_1",
        "no2_roll_mean",
        "eurostat_elderly_share",
        "label_raw_pm25",
        "temperature",
        "hour_sin",
    )
    filtered = classifier_feature_columns(features)
    assert "pm25" not in filtered
    assert "no2" not in filtered
    assert "pm25_lag_1" not in filtered
    assert "no2_roll_mean" not in filtered
    assert "eurostat_elderly_share" not in filtered
    assert "label_raw_pm25" not in filtered
    assert "temperature" in filtered
    assert "hour_sin" in filtered


def test_derive_risk_labels_prefers_label_raw_snapshots() -> None:
    frame = pd.DataFrame(
        {
            "pm25": [0.0],
            "label_raw_pm25": [40.0],
            "no2": [0.0],
            "label_raw_no2": [10.0],
            "eurostat_elderly_share": [1.0],
            "label_raw_eurostat_elderly_share": [0.10],
            "eurostat_children_share": [1.0],
            "label_raw_eurostat_children_share": [0.10],
        },
    )
    assert derive_risk_labels(frame).iloc[0] == int(RiskLevel.HIGH)


def test_custom_thresholds() -> None:
    config = RiskLabelConfig(
        thresholds=RiskThresholds(
            pm25_low=10.0,
            pm25_moderate=20.0,
            no2_low=10.0,
            no2_moderate=20.0,
        ),
        vulnerability=VulnerabilityWeights(boost_steps=0),
    )
    frame = pd.DataFrame({"pm25": [12.0], "no2": [5.0]})
    assert derive_risk_labels(frame, config=config).iloc[0] == int(RiskLevel.MODERATE)
