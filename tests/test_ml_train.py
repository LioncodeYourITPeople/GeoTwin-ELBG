"""Tests for Random Forest training on exported datasets."""

from __future__ import annotations

from pathlib import Path

import pytest

from ml.data.export import export_dataset
from ml.random_forest.train import TrainConfig, train_random_forest
from tests.test_ml_dataset import _build_config, _pollution_frame

pytest.importorskip("sklearn")


def _export_sample_dataset(tmp_path: Path) -> Path:
    from ml.data.clean import clean_frame
    from ml.data.features import engineer_features
    from ml.data.split import split_and_scale

    config = _build_config(tmp_path)
    frame = _pollution_frame()
    frame["temperature"] = 18.0
    frame["relative_humidity"] = 50.0
    frame["wind_speed"] = 2.5
    cleaned, report = clean_frame(frame, config)
    featured = engineer_features(cleaned, config)
    splits = split_and_scale(featured, config)
    export_dataset(
        splits,
        config,
        warnings=[],
        clean_report=report,
        source_row_counts={"air_quality": len(frame)},
    )
    return config.output_dir


def test_train_random_forest_writes_model_and_metrics(tmp_path: Path) -> None:
    dataset_dir = _export_sample_dataset(tmp_path)
    output_dir = tmp_path / "models"

    result = train_random_forest(
        TrainConfig(dataset_dir=dataset_dir, output_dir=output_dir),
    )

    assert result.model_path.exists()
    assert result.metrics_path.exists()
    assert result.val_mae
    assert "pm25" in result.val_mae
