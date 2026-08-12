"""End-to-end smoke test: synthetic dataset → train → inference."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier

pytest.importorskip("torch")

from ml.forest.risk import classifier_feature_columns
from ml.inference.lstm import run_lstm_forecast
from ml.inference.risk import run_risk_scoring
from ml.prediction.config import LstmConfig
from ml.prediction.export import export_model_bundle
from ml.prediction.train import train_lstm
from tests.test_ml_prediction import _write_synthetic_dataset


def test_train_lstm_and_rf_then_run_inference_smoke(tmp_path: Path) -> None:
    """CI smoke: train both models on fixtures and produce forecast + risk scores."""
    paths = _write_synthetic_dataset(tmp_path, n_rows=120)
    lstm_config = LstmConfig(
        lookback_steps=12,
        forecast_steps=8,
        hidden_units=16,
        batch_size=8,
        max_epochs=2,
        patience=2,
        min_train_windows=1,
    )
    lstm_dir = tmp_path / "lstm"
    train_lstm(paths, lstm_config, output_dir=lstm_dir)
    export_model_bundle(paths, lstm_dir, output_dir=lstm_dir)

    scaled_frame = pd.read_parquet(paths.train_path)
    manifest = json.loads(paths.manifest_path.read_text(encoding="utf-8"))
    feature_columns = tuple(manifest["feature_columns"])
    scaler = joblib.load(paths.scaler_path)
    # Simulate live unscaled features; inference applies the training scaler.
    unscaled = scaled_frame.copy()
    unscaled.loc[:, list(feature_columns)] = scaler.inverse_transform(
        scaled_frame[list(feature_columns)].astype(float),
    )

    forecast = run_lstm_forecast(
        unscaled,
        model_dir=lstm_dir,
        dataset_dir=paths.dataset_dir,
        forecast_horizons_hours=(48,),
    )
    assert forecast.forecasts
    assert forecast.forecasts[0].pm25 > 0

    clf_features = classifier_feature_columns(feature_columns)
    labels = np.random.default_rng(42).integers(0, 3, len(scaled_frame))
    rf_model = RandomForestClassifier(n_estimators=10, random_state=42)
    rf_model.fit(scaled_frame[list(clf_features)], labels)

    rf_dir = tmp_path / "rf"
    rf_dir.mkdir()
    joblib.dump(rf_model, rf_dir / "model.joblib")

    risk = run_risk_scoring(
        unscaled,
        model_dir=rf_dir,
        dataset_dir=paths.dataset_dir,
    )
    assert risk.scores
    assert risk.scores[0].pilot_case == "nestos"
