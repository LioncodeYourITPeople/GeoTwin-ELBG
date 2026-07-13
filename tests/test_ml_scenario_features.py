"""Tests for scenario feature loading."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from ml.inference.config import InferenceConfig
from ml.inference.errors import InsufficientDataError
from ml.inference.features import (
    build_scenario_inference_frame,
    has_sufficient_lookback,
    load_dataset_history_frame,
)
from tests.test_ml_prediction import _synthetic_frame, _write_synthetic_dataset


def test_has_sufficient_lookback() -> None:
    frame = _synthetic_frame(n_rows=30)
    assert has_sufficient_lookback(frame, ("nestos",), lookback_steps=24)
    assert not has_sufficient_lookback(frame, ("nestos",), lookback_steps=40)


def test_load_dataset_history_frame_uses_dataset_tail(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=120)
    config = InferenceConfig(
        dataset_dir=paths.dataset_dir,
        pilot_cases=("nestos",),
        history_days=90,
    )
    frame, _ = load_dataset_history_frame(config)
    assert len(frame) >= 24
    assert set(frame["pilot_case"]) == {"nestos"}


@patch(
    "ml.inference.features.build_inference_frame",
    side_effect=InsufficientDataError("no live data"),
)
def test_build_scenario_inference_frame_prefers_dataset(
    _mock_live: object,
    tmp_path: Path,
) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=120)
    config = InferenceConfig(
        dataset_dir=paths.dataset_dir,
        pilot_cases=("nestos",),
        history_days=90,
    )
    frame, warnings = build_scenario_inference_frame(config, lookback_steps=24)
    assert len(frame) >= 24
    assert any("training dataset" in warning.lower() for warning in warnings)


def test_load_dataset_history_frame_expands_when_history_window_is_sparse(
    tmp_path: Path,
) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=120)
    config = InferenceConfig(
        dataset_dir=paths.dataset_dir,
        pilot_cases=("nestos",),
        history_days=3,
    )
    frame, warnings = load_dataset_history_frame(config, min_rows_per_pilot=24)
    assert len(frame) >= 24
    assert any("expanded dataset history" in warning for warning in warnings)


def test_build_scenario_inference_frame_raises_when_lookback_unavailable(
    tmp_path: Path,
) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=20)
    config = InferenceConfig(
        dataset_dir=paths.dataset_dir,
        pilot_cases=("nestos",),
        history_days=90,
    )
    with patch(
        "ml.inference.features.build_inference_frame",
        side_effect=InsufficientDataError("no live data"),
    ):
        with pytest.raises(InsufficientDataError, match="Insufficient history"):
            build_scenario_inference_frame(config, lookback_steps=24)


def test_build_scenario_inference_frame_merges_multiple_pilots(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=80)
    sandanski = _synthetic_frame(pilot_case="sandanski", n_rows=80)
    train = pd.read_parquet(paths.dataset_dir / "train.parquet")
    combined = pd.concat([train, sandanski.iloc[: int(80 * 0.7)]], ignore_index=True)
    combined.to_parquet(paths.dataset_dir / "train.parquet", index=False)

    config = InferenceConfig(
        dataset_dir=paths.dataset_dir,
        pilot_cases=("nestos", "sandanski"),
        history_days=365,
    )
    frame, _ = load_dataset_history_frame(config)
    counts = frame.groupby("pilot_case").size()
    assert counts.get("nestos", 0) >= 24
    assert counts.get("sandanski", 0) >= 24
