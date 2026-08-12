"""Training loop with early stopping for the LSTM forecaster."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

from ml.prediction.config import DatasetPaths, LstmConfig, TrainResult
from ml.prediction.dataset import SplitSequences, load_split_sequences, make_dataloader
from ml.prediction.io import json_default, load_split_frame
from ml.prediction.metrics import compute_metrics
from ml.prediction.model import EncoderDecoderLSTM

if TYPE_CHECKING:
    from ml.ops.tracking import RunContext


class PredictionTrainError(RuntimeError):
    """Raised when training cannot proceed."""


def _empty_train_windows_message(
    paths: DatasetPaths,
    sequences: SplitSequences,
    config: LstmConfig,
) -> str:
    train_frame = load_split_frame(paths, "train")
    min_rows = config.lookback_steps + config.forecast_steps
    per_pilot = (
        train_frame.groupby("pilot_case", sort=False).size().to_dict()
        if not train_frame.empty
        else {}
    )
    pilot_summary = ", ".join(
        f"{pilot}={count}" for pilot, count in sorted(per_pilot.items())
    ) or "no train rows"

    parts = [
        "No training sequence windows available.",
        f"Need at least {min_rows} train rows per pilot "
        f"(lookback_steps={config.lookback_steps} + "
        f"forecast_steps={config.forecast_steps}); train split has {pilot_summary}.",
    ]
    if sequences.warnings:
        parts.append("Warnings: " + "; ".join(sequences.warnings))
    parts.append(
        "Run POST /api/ml/datasets/build after ingestion pipelines, "
        "or widen the date range / reduce lookback_steps and forecast_steps.",
    )
    return " ".join(parts)


def _set_seed(seed: int) -> None:
    torch.manual_seed(seed)
    np.random.seed(seed)


def _predict_loader(
    model: EncoderDecoderLSTM,
    loader: DataLoader,
    device: torch.device,
) -> tuple[np.ndarray, np.ndarray]:
    model.eval()
    preds: list[np.ndarray] = []
    truths: list[np.ndarray] = []
    with torch.no_grad():
        for features, targets in loader:
            features = features.to(device)
            outputs = model(features, teacher_forcing=0.0)
            preds.append(outputs.cpu().numpy())
            truths.append(targets.numpy())
    if not preds:
        return (
            np.empty((0, model.forecast_steps, model.n_targets), dtype=np.float32),
            np.empty((0, model.forecast_steps, model.n_targets), dtype=np.float32),
        )
    return np.concatenate(preds, axis=0), np.concatenate(truths, axis=0)


def _run_epoch(
    model: EncoderDecoderLSTM,
    loader: DataLoader,
    *,
    optimizer: torch.optim.Optimizer,
    criterion: nn.Module,
    device: torch.device,
    teacher_forcing: float,
) -> float:
    model.train()
    losses: list[float] = []
    for features, targets in loader:
        features = features.to(device)
        targets = targets.to(device)
        optimizer.zero_grad()
        outputs = model(features, targets, teacher_forcing=teacher_forcing)
        loss = criterion(outputs, targets)
        loss.backward()
        optimizer.step()
        losses.append(float(loss.item()))
    return float(np.mean(losses)) if losses else 0.0


def build_model(
    sequences: SplitSequences,
    config: LstmConfig,
) -> EncoderDecoderLSTM:
    return EncoderDecoderLSTM.from_config(
        n_features=sequences.train.n_features,
        n_targets=sequences.train.n_targets,
        forecast_steps=config.forecast_steps,
        hidden_units=config.hidden_units,
        encoder_layers=config.encoder_layers,
        decoder_layers=config.decoder_layers,
        dropout=config.dropout,
    )


def train_lstm(
    paths: DatasetPaths,
    config: LstmConfig,
    *,
    output_dir: Path,
    run: RunContext | None = None,
) -> TrainResult:
    """Train encoder-decoder LSTM and persist the best checkpoint."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    _set_seed(config.seed)
    sequences = load_split_sequences(paths, config)
    warnings = list(sequences.warnings)
    if sequences.train.n_samples == 0:
        raise PredictionTrainError(
            _empty_train_windows_message(paths, sequences, config),
        )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = build_model(sequences, config).to(device)
    train_loader = make_dataloader(sequences.train, config=config, shuffle=True)
    val_loader = make_dataloader(sequences.val, config=config, shuffle=False)

    optimizer = torch.optim.Adam(model.parameters(), lr=config.learning_rate)
    criterion = nn.MSELoss()

    best_val_rmse = float("inf")
    best_state: dict[str, torch.Tensor] | None = None
    epochs_without_improvement = 0
    epochs_run = 0
    history: list[dict[str, float]] = []

    for epoch in range(1, config.max_epochs + 1):
        epochs_run = epoch
        train_loss = _run_epoch(
            model,
            train_loader,
            optimizer=optimizer,
            criterion=criterion,
            device=device,
            teacher_forcing=config.teacher_forcing,
        )

        y_pred, y_true = _predict_loader(model, val_loader, device)
        if y_true.size == 0:
            val_rmse = train_loss
        else:
            metrics = compute_metrics(
                y_true,
                y_pred,
                target_columns=sequences.target_columns,
                eval_horizons=config.eval_horizons,
            )
            val_rmse = float(metrics["overall"]["eval_horizon_rmse_mean"])

        history.append({"epoch": float(epoch), "train_loss": train_loss, "val_rmse": val_rmse})
        if run is not None:
            run.log_metrics(
                {"train_loss": train_loss, "val_rmse": val_rmse},
                step=epoch,
            )

        if best_state is None or val_rmse < best_val_rmse:
            best_val_rmse = val_rmse
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1
            if epochs_without_improvement >= config.patience:
                break

    if best_state is None:
        raise PredictionTrainError("Training finished without a valid checkpoint")

    checkpoint_path = output_dir / "best_model.pt"
    torch.save(best_state, checkpoint_path)

    if sequences.train.n_samples > 0:
        from ml.explainability.lstm_shap import write_shap_background

        write_shap_background(sequences.train.features, output_dir, seed=config.seed)

    training_meta = {
        "config": asdict(config),
        "feature_columns": list(sequences.feature_columns),
        "target_columns": list(sequences.target_columns),
        "history": history,
        "best_val_rmse": best_val_rmse,
        "epochs_run": epochs_run,
        "device": str(device),
        "dataset_dir": str(paths.dataset_dir),
    }
    (output_dir / "training_meta.json").write_text(
        json.dumps(training_meta, indent=2, default=json_default),
        encoding="utf-8",
    )

    return TrainResult(
        output_dir=output_dir,
        best_checkpoint=checkpoint_path,
        epochs_run=epochs_run,
        best_val_rmse=best_val_rmse,
        warnings=warnings,
    )


def train_with_overrides(
    paths: DatasetPaths,
    base_config: LstmConfig,
    *,
    output_dir: Path,
    overrides: dict[str, object],
) -> TrainResult:
    config = replace(base_config, **overrides)
    return train_lstm(paths, config, output_dir=output_dir)
