"""Tests for synthetic ML training data generation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ml.data.synthetic import (
    DummyDatasetConfig,
    build_dummy_dataset,
    build_synthetic_source_frames,
    generate_pollution_frame,
)
from ml.prediction.config import LstmConfig
from ml.prediction.sequences import build_sequences, sequence_warnings

pytest.importorskip("geopandas")
pytest.importorskip("sklearn")


def test_generate_pollution_frame_covers_pilot_cases(tmp_path: Path) -> None:
    config = DummyDatasetConfig(
        output_dir=tmp_path / "out",
        history_days=30,
    ).to_build_config()
    frame = generate_pollution_frame(config, seed=7)
    assert set(frame["pilot_case"].unique()) == {"nestos", "sandanski"}
    assert len(frame) >= 30 * 4 * 2


def test_build_dummy_dataset_exports_artifacts(tmp_path: Path) -> None:
    output = tmp_path / "training"
    config = DummyDatasetConfig(output_dir=output, history_days=120)
    result = build_dummy_dataset(config)

    assert result.train_rows > 50
    assert result.val_rows > 0
    assert result.test_rows > 0
    assert (output / "train.parquet").is_file()
    assert (output / "dataset_manifest.json").is_file()

    manifest = json.loads((output / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert "pm25" in manifest["target_columns"]
    assert manifest["row_counts"]["train"] == result.train_rows


def test_dummy_dataset_has_enough_lstm_windows(tmp_path: Path) -> None:
    output = tmp_path / "training"
    build_dummy_dataset(DummyDatasetConfig(output_dir=output, history_days=120))

    import pandas as pd

    train = pd.read_parquet(output / "train.parquet")
    manifest = json.loads((output / "dataset_manifest.json").read_text(encoding="utf-8"))
    lstm_config = LstmConfig(min_train_windows=50)
    batch = build_sequences(
        train,
        feature_columns=tuple(manifest["feature_columns"]),
        target_columns=tuple(manifest["target_columns"]),
        config=lstm_config,
    )
    warnings = sequence_warnings(batch, lstm_config, "train")
    assert batch.n_samples >= 50
    assert not any("no sequence windows" in w for w in warnings)


def test_synthetic_source_frames_include_all_sources(tmp_path: Path) -> None:
    config = DummyDatasetConfig(output_dir=tmp_path / "out").to_build_config()
    sources = build_synthetic_source_frames(config)
    assert not sources.pollution.empty
    assert not sources.weather.empty
    assert not sources.satellite.empty
    assert not sources.osm.empty
    assert not sources.eurostat.empty
    assert any("Synthetic dummy data" in w for w in sources.warnings)
