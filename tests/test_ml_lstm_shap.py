"""Tests for LSTM SHAP GradientExplainer wiring."""

from __future__ import annotations

import numpy as np
import torch

from ml.explainability.lstm_shap import _HorizonTargetHead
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
    background = torch.zeros(4, 5, 3)
    features = torch.randn(2, 5, 3)
    explainer = shap.GradientExplainer(head, background)
    shap_values = explainer.shap_values(features)
    arr = np.asarray(shap_values)
    assert arr.shape[:3] == (2, 5, 3)
