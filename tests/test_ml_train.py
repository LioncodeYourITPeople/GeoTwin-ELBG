"""Tests for Random Forest health risk classification."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ml.data.export import export_dataset
from ml.forest.evaluate import evaluate_random_forest
from ml.forest.score import ScoreConfig, score_random_forest
from ml.forest.train import TrainConfig, train_random_forest
from tests.test_ml_dataset import _build_config, _pollution_frame

pytest.importorskip("sklearn")


def _export_sample_dataset(tmp_path: Path) -> Path:
    from ml.data.clean import clean_frame
    from ml.data.features import engineer_features
    from ml.data.labels import snapshot_label_columns
    from ml.data.split import split_and_scale

    config = _build_config(tmp_path)
    frame = _pollution_frame()
    frame["temperature"] = 18.0
    frame["relative_humidity"] = 50.0
    frame["wind_speed"] = 2.5
    frame.loc[frame.index % 4 == 0, "pm25"] = 40.0
    frame.loc[frame.index % 5 == 0, "no2"] = 55.0
    cleaned, report = clean_frame(frame, config)
    featured = snapshot_label_columns(engineer_features(cleaned, config))
    splits = split_and_scale(featured, config)
    export_dataset(
        splits,
        config,
        warnings=[],
        clean_report=report,
        source_row_counts={"air_quality": len(frame)},
    )
    return config.output_dir


def test_train_random_forest_writes_classifier_and_metrics(tmp_path: Path) -> None:
    dataset_dir = _export_sample_dataset(tmp_path)
    output_dir = tmp_path / "models"

    result = train_random_forest(
        TrainConfig(dataset_dir=dataset_dir, output_dir=output_dir),
    )

    assert result.model_path.exists()
    assert result.metrics_path.exists()
    assert result.val_accuracy is not None
    assert result.feature_importance

    metrics = json.loads(result.metrics_path.read_text(encoding="utf-8"))
    assert metrics["task"] == "health_risk_classification"
    assert metrics["confusion_matrix"]
    assert metrics["feature_importance"]


def test_evaluate_random_forest_reports_test_split(tmp_path: Path) -> None:
    dataset_dir = _export_sample_dataset(tmp_path)
    output_dir = tmp_path / "models"
    train_random_forest(TrainConfig(dataset_dir=dataset_dir, output_dir=output_dir))

    report = evaluate_random_forest(output_dir, dataset_dir)
    assert report["task"] == "health_risk_classification"
    assert "test" in report["splits"]
    assert report["splits"]["test"]["metrics"]["accuracy"] is not None


def test_score_random_forest_exports_geojson(tmp_path: Path) -> None:
    dataset_dir = _export_sample_dataset(tmp_path)
    output_dir = tmp_path / "models"
    train_random_forest(TrainConfig(dataset_dir=dataset_dir, output_dir=output_dir))

    result = score_random_forest(
        ScoreConfig(
            model_dir=output_dir,
            dataset_dir=dataset_dir,
            split="test",
        ),
    )

    assert result.scores_path.exists()
    assert result.red_zones_path.exists()
    payload = json.loads(result.red_zones_path.read_text(encoding="utf-8"))
    assert payload["type"] == "FeatureCollection"
    for feature in payload["features"]:
        assert feature["properties"]["risk_level"] == "high"
        assert "vulnerability_score" in feature["properties"]
