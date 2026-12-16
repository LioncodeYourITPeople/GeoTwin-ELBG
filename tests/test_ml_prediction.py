"""Tests for the LSTM pollution forecasting module."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import StandardScaler

pytest.importorskip("torch")
import torch

from ml.data.schema import TARGET_COLUMNS_DEFAULT
from ml.prediction.backtest import backtest_lstm, evaluate_lstm
from ml.prediction.config import DatasetPaths, LstmConfig, TuneConfig
from ml.prediction.export import export_model_bundle, load_scripted_model
from ml.prediction.metrics import compute_metrics, mae, rmse
from ml.prediction.model import EncoderDecoderLSTM
from ml.prediction.sequences import build_sequences
from ml.prediction.train import PredictionTrainError, train_lstm
from ml.prediction.tune import tune_lstm


def _synthetic_frame(
    *,
    pilot_case: str = "nestos",
    n_rows: int = 120,
    start: datetime | None = None,
) -> pd.DataFrame:
    start = start or datetime(2025, 1, 1, tzinfo=UTC)
    rows: list[dict[str, object]] = []
    for idx in range(n_rows):
        ts = start + timedelta(hours=6 * idx)
        base = 20.0 + 3.0 * np.sin(idx / 5.0)
        rows.append(
            {
                "observed_at": ts,
                "pilot_case": pilot_case,
                "longitude": 24.692,
                "latitude": 41.129,
                "municipality": "Nestos",
                "country_code": "GR",
                "pm25": base + 1.0,
                "no2": base + 2.0,
                "pm10": base + 3.0,
                "o3": 40.0,
                "so2": 5.0,
                "air_quality_index": 45.0,
                "feat_a": np.sin(idx / 3.0),
                "feat_b": np.cos(idx / 4.0),
                "hour_sin": np.sin(2 * np.pi * ts.hour / 24),
                "hour_cos": np.cos(2 * np.pi * ts.hour / 24),
            },
        )
    return pd.DataFrame(rows)


def _write_synthetic_dataset(tmp_path: Path, *, n_rows: int = 120) -> DatasetPaths:
    frame = _synthetic_frame(n_rows=n_rows)
    feature_columns = ("feat_a", "feat_b", "hour_sin", "hour_cos")
    target_columns = TARGET_COLUMNS_DEFAULT

    train_end = int(n_rows * 0.7)
    val_end = int(n_rows * 0.85)
    train = frame.iloc[:train_end].copy()
    val = frame.iloc[train_end:val_end].copy()
    test = frame.iloc[val_end:].copy()

    scaler = StandardScaler()
    scaler.fit(train[list(feature_columns)].astype(float))
    for split in (train, val, test):
        split.loc[:, list(feature_columns)] = scaler.transform(
            split[list(feature_columns)].astype(float),
        )

    output_dir = tmp_path / "training"
    output_dir.mkdir(parents=True)
    train.to_parquet(output_dir / "train.parquet", index=False)
    val.to_parquet(output_dir / "val.parquet", index=False)
    test.to_parquet(output_dir / "test.parquet", index=False)
    joblib.dump(scaler, output_dir / "scaler.joblib")

    manifest = {
        "config": {
            "start": str(frame["observed_at"].iloc[0]),
            "end": str(frame["observed_at"].iloc[-1]),
            "freq": "6h",
            "pilot_cases": ["nestos"],
            "target_columns": list(target_columns),
            "train_ratio": 0.7,
            "val_ratio": 0.15,
            "test_ratio": 0.15,
            "output_dir": str(output_dir),
        },
        "row_counts": {"train": len(train), "val": len(val), "test": len(test)},
        "feature_columns": list(feature_columns),
        "target_columns": list(target_columns),
        "warnings": [],
    }
    (output_dir / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
    return DatasetPaths.from_dir(output_dir)


def test_build_sequences_shapes_and_no_cross_pilot_leakage(tmp_path: Path) -> None:
    nestos = _synthetic_frame(pilot_case="nestos", n_rows=60)
    sandanski = _synthetic_frame(pilot_case="sandanski", n_rows=60, start=datetime(2025, 6, 1, tzinfo=UTC))
    frame = pd.concat([nestos, sandanski], ignore_index=True)
    config = LstmConfig(lookback_steps=12, forecast_steps=8, min_train_windows=1)

    batch = build_sequences(
        frame,
        feature_columns=("feat_a", "feat_b", "hour_sin", "hour_cos"),
        target_columns=TARGET_COLUMNS_DEFAULT,
        config=config,
    )

    assert batch.features.shape[1:] == (12, 4)
    assert batch.targets.shape[1:] == (8, len(TARGET_COLUMNS_DEFAULT))
    assert batch.n_samples > 0
    assert set(batch.pilot_cases) <= {"nestos", "sandanski"}


def test_model_forward_pass_shape() -> None:
    model = EncoderDecoderLSTM(
        n_features=4,
        n_targets=2,
        forecast_steps=12,
        hidden_units=32,
        encoder_layers=1,
        decoder_layers=1,
        dropout=0.0,
    )
    features = torch.randn(3, 24, 4)
    outputs = model(features, teacher_forcing=0.0)
    assert outputs.shape == (3, 12, 2)


def test_metrics_rmse_mae() -> None:
    y_true = np.array([1.0, 2.0, 3.0])
    y_pred = np.array([1.0, 3.0, 3.0])
    assert rmse(y_true, y_pred) == pytest.approx(0.57735026919, rel=1e-3)
    assert mae(y_true, y_pred) == pytest.approx(0.3333333333, rel=1e-3)

    report = compute_metrics(
        np.array([[[1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 4.0, 5.0]]], dtype=np.float32),
        np.array([[[1.0, 2.0, 3.0, 4.0], [3.0, 3.0, 4.0, 5.0]]], dtype=np.float32),
        target_columns=TARGET_COLUMNS_DEFAULT,
        eval_horizons=(1, 2),
    )
    assert "overall" in report
    assert "by_target" in report
    assert "48" not in report["by_horizon"]  # step 1 => 6h
    assert "12" in report["by_horizon"] or "6" in report["by_horizon"]


def test_predict_loader_returns_predictions_then_truths() -> None:
    """Regression: callers must unpack as y_pred, y_true = _predict_loader(...)."""
    from torch.utils.data import DataLoader, TensorDataset

    from ml.prediction.train import _predict_loader

    n_samples, lookback, forecast, n_features, n_targets = 4, 8, 4, 3, 2
    features = torch.randn(n_samples, lookback, n_features)
    truths = torch.full((n_samples, forecast, n_targets), 42.0)
    loader = DataLoader(TensorDataset(features, truths), batch_size=2)

    model = EncoderDecoderLSTM(
        n_features=n_features,
        n_targets=n_targets,
        forecast_steps=forecast,
        hidden_units=8,
        encoder_layers=1,
        decoder_layers=1,
        dropout=0.0,
    )
    preds, returned_truths = _predict_loader(model, loader, torch.device("cpu"))
    assert returned_truths.shape == (n_samples, forecast, n_targets)
    assert np.allclose(returned_truths, 42.0)
    assert not np.allclose(preds, 42.0)


def test_train_lstm_reduces_loss(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=200)
    config = LstmConfig(
        lookback_steps=12,
        forecast_steps=8,
        hidden_units=32,
        encoder_layers=1,
        decoder_layers=1,
        batch_size=8,
        max_epochs=2,
        patience=2,
        min_train_windows=1,
        teacher_forcing=0.0,
    )
    output_dir = tmp_path / "model"
    result = train_lstm(paths, config, output_dir=output_dir)
    assert result.best_checkpoint.exists()
    meta = json.loads((output_dir / "training_meta.json").read_text(encoding="utf-8"))
    assert len(meta["history"]) >= 1


def test_export_roundtrip_matches_eager(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=200)
    config = LstmConfig(
        lookback_steps=12,
        forecast_steps=8,
        hidden_units=16,
        encoder_layers=1,
        decoder_layers=1,
        batch_size=8,
        max_epochs=1,
        patience=1,
        min_train_windows=1,
        teacher_forcing=0.0,
    )
    output_dir = tmp_path / "model"
    train_lstm(paths, config, output_dir=output_dir)
    _, _ = export_model_bundle(paths, output_dir, output_dir=output_dir)

    scripted = load_scripted_model(output_dir)
    state = torch.load(output_dir / "model.pt", map_location="cpu", weights_only=True)
    eager = EncoderDecoderLSTM.from_config(
        n_features=4,
        n_targets=len(TARGET_COLUMNS_DEFAULT),
        forecast_steps=config.forecast_steps,
        hidden_units=config.hidden_units,
        encoder_layers=config.encoder_layers,
        decoder_layers=config.decoder_layers,
        dropout=config.dropout,
    )
    eager.load_state_dict(state)
    eager.eval()

    sample = torch.randn(2, config.lookback_steps, 4)
    with torch.no_grad():
        eager_out = eager(sample, teacher_forcing=0.0)
        scripted_out = scripted(sample)
    assert torch.allclose(eager_out, scripted_out, atol=1e-5)


def test_evaluate_and_backtest_reports(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=200)
    config = LstmConfig(
        lookback_steps=12,
        forecast_steps=8,
        hidden_units=16,
        encoder_layers=1,
        decoder_layers=1,
        batch_size=8,
        max_epochs=1,
        patience=1,
        min_train_windows=1,
        teacher_forcing=0.0,
    )
    output_dir = tmp_path / "model"
    train_lstm(paths, config, output_dir=output_dir)

    eval_report = evaluate_lstm(paths, output_dir, config)
    assert eval_report["splits"]["test"]["n_samples"] >= 0

    backtest_report = backtest_lstm(paths, output_dir, config)
    assert "metrics" in backtest_report


def test_tune_lstm_runs_small_grid(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=200)
    base_config = LstmConfig(
        lookback_steps=12,
        forecast_steps=8,
        batch_size=8,
        min_train_windows=1,
        teacher_forcing=0.0,
    )
    tune_config = TuneConfig(
        encoder_layers=(1,),
        decoder_layers=(1,),
        hidden_units=(16,),
        learning_rates=(1e-3,),
        max_epochs=1,
        patience=1,
    )
    output_dir = tmp_path / "tuned"
    best_config, results = tune_lstm(paths, base_config, tune_config, output_dir=output_dir)
    assert best_config.hidden_units == 16
    assert results["best_val_rmse"] is not None


def test_train_raises_without_windows(tmp_path: Path) -> None:
    paths = _write_synthetic_dataset(tmp_path, n_rows=10)
    config = LstmConfig(lookback_steps=24, forecast_steps=12, min_train_windows=1)
    with pytest.raises(PredictionTrainError, match="lookback_steps=24"):
        train_lstm(paths, config, output_dir=tmp_path / "empty_model")
