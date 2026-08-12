"""Tests for LSTM SHAP GradientExplainer wiring."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import torch

from ml.explainability.lstm_shap import (
    SHAP_BACKGROUND_FILENAME,
    _HorizonTargetHead,
    load_shap_background,
    resolve_shap_background,
    sample_shap_background,
    write_shap_background,
)
from ml.prediction.model import EncoderDecoderLSTM


def test_horizon_target_head_returns_batch_by_one() -> None:
    model = EncoderDecoderLSTM(
        n_features=4,
        n_targets=2,
        forecast_steps=3,
        hidden_units=8,
        encoder_layers=1,
        decoder_layers=1,
        dropout=0.0,
    )
    model.eval()
    head = _HorizonTargetHead(model, step_idx=1, target_idx=0)
    features = torch.randn(5, 6, 4)
    outputs = head(features)
    assert outputs.shape == (5, 1)


def test_gradient_explainer_accepts_horizon_head() -> None:
    import shap

    model = EncoderDecoderLSTM(
        n_features=3,
        n_targets=2,
        forecast_steps=2,
        hidden_units=8,
        encoder_layers=1,
        decoder_layers=1,
        dropout=0.0,
    )
    model.eval()
    head = _HorizonTargetHead(model, step_idx=0, target_idx=0)
    windows = np.random.default_rng(0).normal(size=(8, 5, 3)).astype(np.float32)
    background = torch.from_numpy(sample_shap_background(windows, n=4, seed=0))
    features = torch.from_numpy(windows[:2])
    explainer = shap.GradientExplainer(head, background)
    shap_values = explainer.shap_values(features)
    arr = np.asarray(shap_values)
    assert arr.shape[:3] == (2, 5, 3)


def test_sample_shap_background_not_all_zeros() -> None:
    windows = np.random.default_rng(1).normal(size=(20, 4, 3)).astype(np.float32)
    background = sample_shap_background(windows, n=8, seed=1)
    assert background.shape == (8, 4, 3)
    assert not np.allclose(background, 0.0)


def test_write_and_load_shap_background(tmp_path: Path) -> None:
    windows = np.random.default_rng(2).normal(size=(12, 3, 2)).astype(np.float32)
    path = write_shap_background(windows, tmp_path, n=5, seed=2)
    assert path.name == SHAP_BACKGROUND_FILENAME
    loaded = load_shap_background(tmp_path)
    assert loaded is not None
    assert loaded.shape == (5, 3, 2)


def test_resolve_prefers_artifact_over_batch(tmp_path: Path) -> None:
    artifact_windows = np.ones((6, 2, 2), dtype=np.float32)
    write_shap_background(artifact_windows, tmp_path, n=6, seed=0)
    batch = np.full((4, 2, 2), 7.0, dtype=np.float32)
    background, source = resolve_shap_background(batch, model_dir=tmp_path)
    assert source == "artifact"
    assert torch.allclose(background, torch.ones_like(background))


def test_resolve_falls_back_to_batch_sample(tmp_path: Path) -> None:
    batch = np.random.default_rng(3).normal(size=(10, 2, 2)).astype(np.float32)
    background, source = resolve_shap_background(batch, model_dir=tmp_path, n=4, seed=3)
    assert source == "batch_sample"
    assert background.shape[0] == 4
    assert not torch.allclose(background, torch.zeros_like(background))
