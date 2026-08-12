"""Rolling-origin backtesting for LSTM forecasts."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import DataLoader

from ml.prediction.config import DatasetPaths, LstmConfig
from ml.prediction.dataset import PollutionSequenceDataset, load_split_sequences, make_dataloader
from ml.prediction.io import json_default, load_manifest
from ml.prediction.metrics import compute_metrics
from ml.prediction.model import EncoderDecoderLSTM
from ml.prediction.train import _predict_loader, build_model


def _load_trained_model(
    model_dir: Path,
    sequences,
    config: LstmConfig,
) -> EncoderDecoderLSTM:
    checkpoint = model_dir / "best_model.pt"
    if not checkpoint.exists():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint}")
    model = build_model(sequences, config)
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model.load_state_dict(state)
    model.eval()
    return model


def _load_config(model_dir: Path, fallback: LstmConfig) -> LstmConfig:
    meta_path = model_dir / "training_meta.json"
    if not meta_path.exists():
        return fallback
    data = json.loads(meta_path.read_text(encoding="utf-8"))
    config_data = data.get("config", {})
    return LstmConfig(
        lookback_steps=int(config_data.get("lookback_steps", fallback.lookback_steps)),
        forecast_steps=int(config_data.get("forecast_steps", fallback.forecast_steps)),
        eval_horizons=tuple(config_data.get("eval_horizons", fallback.eval_horizons)),
        encoder_layers=int(config_data.get("encoder_layers", fallback.encoder_layers)),
        decoder_layers=int(config_data.get("decoder_layers", fallback.decoder_layers)),
        hidden_units=int(config_data.get("hidden_units", fallback.hidden_units)),
        dropout=float(config_data.get("dropout", fallback.dropout)),
        teacher_forcing=float(config_data.get("teacher_forcing", fallback.teacher_forcing)),
        learning_rate=float(config_data.get("learning_rate", fallback.learning_rate)),
        batch_size=int(config_data.get("batch_size", fallback.batch_size)),
        max_epochs=int(config_data.get("max_epochs", fallback.max_epochs)),
        patience=int(config_data.get("patience", fallback.patience)),
        seed=int(config_data.get("seed", fallback.seed)),
        min_train_windows=int(config_data.get("min_train_windows", fallback.min_train_windows)),
        feature_nan_threshold=float(
            config_data.get("feature_nan_threshold", fallback.feature_nan_threshold),
        ),
    )


def evaluate_split(
    model: EncoderDecoderLSTM,
    loader: DataLoader,
    *,
    target_columns: tuple[str, ...],
    eval_horizons: tuple[int, ...],
    device: torch.device,
    pilot_cases: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    y_pred, y_true = _predict_loader(model, loader, device)
    if y_true.size == 0:
        return {"n_samples": 0, "metrics": {}, "by_pilot": {}}
    metrics = compute_metrics(
        y_true,
        y_pred,
        target_columns=target_columns,
        eval_horizons=eval_horizons,
    )
    by_pilot: dict[str, dict[str, Any]] = {}
    if pilot_cases is not None and len(pilot_cases) == y_true.shape[0]:
        for pilot in sorted(set(pilot_cases)):
            idxs = [i for i, p in enumerate(pilot_cases) if p == pilot]
            if not idxs:
                continue
            sub_true = y_true[idxs]
            sub_pred = y_pred[idxs]
            by_pilot[pilot] = {
                "n": len(idxs),
                "n_samples": len(idxs),
                "metrics": compute_metrics(
                    sub_true,
                    sub_pred,
                    target_columns=target_columns,
                    eval_horizons=eval_horizons,
                ),
                "rmse": float(np.sqrt(np.mean((sub_true - sub_pred) ** 2))),
                "mae": float(np.mean(np.abs(sub_true - sub_pred))),
            }
    return {"n_samples": int(y_true.shape[0]), "metrics": metrics, "by_pilot": by_pilot}


def evaluate_lstm(
    paths: DatasetPaths,
    model_dir: Path,
    config: LstmConfig | None = None,
) -> dict[str, Any]:
    """Evaluate checkpoint on train/val/test splits."""
    model_dir = Path(model_dir)
    config = _load_config(model_dir, config or LstmConfig())
    sequences = load_split_sequences(paths, config)
    model = _load_trained_model(model_dir, sequences, config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = model.to(device)

    report: dict[str, Any] = {
        "model_dir": str(model_dir),
        "dataset_dir": str(paths.dataset_dir),
        "config": asdict(config),
        "splits": {},
        "warnings": list(sequences.warnings),
    }
    for split_name, batch in (
        ("train", sequences.train),
        ("val", sequences.val),
        ("test", sequences.test),
    ):
        loader = make_dataloader(batch, config=config, shuffle=False)
        split_report = evaluate_split(
            model,
            loader,
            target_columns=sequences.target_columns,
            eval_horizons=config.eval_horizons,
            device=device,
            pilot_cases=batch.pilot_cases,
        )
        report["splits"][split_name] = split_report
    # Promote test by_pilot for fairness consumers.
    report["by_pilot"] = (report["splits"].get("test") or {}).get("by_pilot") or {}
    return report


def backtest_lstm(
    paths: DatasetPaths,
    model_dir: Path,
    config: LstmConfig | None = None,
) -> dict[str, Any]:
    """Rolling-origin evaluation on the test split (one window per origin)."""
    model_dir = Path(model_dir)
    config = _load_config(model_dir, config or LstmConfig())
    manifest = load_manifest(paths)
    sequences = load_split_sequences(paths, config)
    model = _load_trained_model(model_dir, sequences, config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = model.to(device)

    test_batch = sequences.test
    if test_batch.n_samples == 0:
        return {
            "model_dir": str(model_dir),
            "dataset_dir": str(paths.dataset_dir),
            "n_origins": 0,
            "metrics": {},
            "warnings": list(sequences.warnings),
        }

    loader = DataLoader(
        PollutionSequenceDataset(test_batch),
        batch_size=1,
        shuffle=False,
    )
    y_pred, y_true = _predict_loader(model, loader, device)
    metrics = compute_metrics(
        y_true,
        y_pred,
        target_columns=sequences.target_columns,
        eval_horizons=config.eval_horizons,
    )

    by_pilot_counts: dict[str, int] = {}
    for pilot in test_batch.pilot_cases:
        by_pilot_counts[pilot] = by_pilot_counts.get(pilot, 0) + 1

    by_pilot_metrics: dict[str, dict[str, Any]] = {}
    if len(test_batch.pilot_cases) == y_true.shape[0]:
        for pilot in sorted(set(test_batch.pilot_cases)):
            idxs = [i for i, p in enumerate(test_batch.pilot_cases) if p == pilot]
            sub_true = y_true[idxs]
            sub_pred = y_pred[idxs]
            by_pilot_metrics[pilot] = {
                "n": len(idxs),
                "n_samples": len(idxs),
                "rmse": float(np.sqrt(np.mean((sub_true - sub_pred) ** 2))),
                "mae": float(np.mean(np.abs(sub_true - sub_pred))),
                "metrics": compute_metrics(
                    sub_true,
                    sub_pred,
                    target_columns=sequences.target_columns,
                    eval_horizons=config.eval_horizons,
                ),
            }

    return {
        "model_dir": str(model_dir),
        "dataset_dir": str(paths.dataset_dir),
        "n_origins": test_batch.n_samples,
        "pilot_cases": manifest.pilot_cases,
        "origins_by_pilot": by_pilot_counts,
        "by_pilot": by_pilot_metrics,
        "first_origin": str(test_batch.observed_at[0]) if test_batch.observed_at else None,
        "last_origin": str(test_batch.observed_at[-1]) if test_batch.observed_at else None,
        "metrics": metrics,
        "warnings": list(sequences.warnings),
    }


def write_evaluation_report(report: dict[str, Any], output_path: Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, default=json_default), encoding="utf-8")
    return output_path
