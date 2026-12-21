"""Export trained LSTM artifacts for production inference."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import torch

from ml.ops.models import MODEL_LSTM_FORECAST, ModelVersionRecord
from ml.ops.config import get_mlops_settings
from ml.ops.registry import register_model_version, sync_registered_artifact_metadata
from ml.ops.store import get_store
from ml.prediction.config import DatasetPaths, LstmConfig
from ml.prediction.dataset import load_split_sequences
from ml.prediction.io import json_default, load_manifest
from ml.prediction.model import EncoderDecoderLSTM
from ml.prediction.torchscript_compat import jit_load, jit_trace
from ml.prediction.train import build_model

if TYPE_CHECKING:
    from ml.ops.tracking import RunContext


def _git_commit() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip() or None


def _load_training_meta(model_dir: Path) -> dict[str, Any]:
    meta_path = model_dir / "training_meta.json"
    if not meta_path.exists():
        return {}
    return json.loads(meta_path.read_text(encoding="utf-8"))


def _load_config(model_dir: Path, fallback: LstmConfig) -> LstmConfig:
    meta = _load_training_meta(model_dir)
    config_data = meta.get("config", {})
    if not config_data:
        return fallback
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


class TorchScriptWrapper(torch.nn.Module):
    """Inference-only wrapper for TorchScript export."""

    def __init__(self, model: EncoderDecoderLSTM) -> None:
        super().__init__()
        self.model = model

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        return self.model(features, teacher_forcing=0.0)


def export_model_bundle(
    paths: DatasetPaths,
    model_dir: Path,
    *,
    output_dir: Path | None = None,
    evaluation_report: dict[str, Any] | None = None,
    model_version: str | None = None,
    run: RunContext | None = None,
) -> tuple[Path, ModelVersionRecord | None]:
    """Package state_dict, TorchScript model, scaler, and manifest."""
    model_dir = Path(model_dir)
    output_dir = Path(output_dir or model_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    config = _load_config(model_dir, LstmConfig())
    sequences = load_split_sequences(paths, config)
    manifest = load_manifest(paths)
    training_meta = _load_training_meta(model_dir)

    checkpoint_path = model_dir / "best_model.pt"
    if not checkpoint_path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    model = build_model(sequences, config)
    state = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    model.load_state_dict(state)
    model.eval()

    model_path = output_dir / "model.pt"
    torch.save(state, model_path)

    example = torch.zeros(1, config.lookback_steps, sequences.train.n_features)
    scripted = jit_trace(TorchScriptWrapper(model), example)
    scripted_path = output_dir / "model_scripted.pt"
    scripted.save(str(scripted_path))

    scaler_dest = output_dir / "scaler.joblib"
    if not scaler_dest.exists():
        shutil.copy2(paths.scaler_path, scaler_dest)

    shap_background_name: str | None = None
    if sequences.train.n_samples > 0:
        from ml.explainability.lstm_shap import SHAP_BACKGROUND_FILENAME, write_shap_background

        write_shap_background(sequences.train.features, output_dir, seed=config.seed)
        shap_background_name = SHAP_BACKGROUND_FILENAME
        if output_dir.resolve() != model_dir.resolve():
            write_shap_background(sequences.train.features, model_dir, seed=config.seed)

    version_record: ModelVersionRecord | None = None
    resolved_version = model_version
    if run is not None and resolved_version is None:
        settings = get_mlops_settings()
        if settings.enabled:
            resolved_version = str(
                get_store(settings).next_model_version(MODEL_LSTM_FORECAST),
            )
            prediction_manifest_run_id = run.run_id
        else:
            prediction_manifest_run_id = None
    else:
        prediction_manifest_run_id = run.run_id if run is not None else None

    prediction_manifest = {
        "model_version": resolved_version or "unregistered",
        "trained_at": datetime.now(UTC).isoformat(),
        "git_commit": _git_commit(),
        "model_type": "encoder_decoder_lstm",
        "framework": "pytorch",
        "artifacts": {
            "state_dict": str(model_path.name),
            "torchscript": str(scripted_path.name),
            "scaler": str(scaler_dest.name),
            **({"shap_background": shap_background_name} if shap_background_name else {}),
        },
        "dataset_dir": str(paths.dataset_dir),
        "config": asdict(config),
        "feature_columns": list(sequences.feature_columns),
        "target_columns": list(sequences.target_columns),
        "pilot_cases": list(manifest.pilot_cases),
        "freq": manifest.freq,
        "training": {
            "best_val_rmse": training_meta.get("best_val_rmse"),
            "epochs_run": training_meta.get("epochs_run"),
            "history": training_meta.get("history", []),
        },
        "evaluation": evaluation_report,
    }
    if prediction_manifest_run_id is not None:
        prediction_manifest["run_id"] = prediction_manifest_run_id
    manifest_path = output_dir / "prediction_manifest.json"
    manifest_path.write_text(
        json.dumps(prediction_manifest, indent=2, default=json_default),
        encoding="utf-8",
    )

    if run is not None:
        version_record = register_model_version(
            MODEL_LSTM_FORECAST,
            run.run_id,
            source_dir=output_dir,
            metrics_summary={
                "best_val_rmse": training_meta.get("best_val_rmse"),
            },
            manifest=prediction_manifest,
            artifact_names=[
                "model.pt",
                "model_scripted.pt",
                "scaler.joblib",
                "prediction_manifest.json",
                "best_model.pt",
                "training_meta.json",
                *(["shap_background.npy"] if shap_background_name else []),
            ],
        )
        if version_record.version > 0:
            prediction_manifest["model_version"] = str(version_record.version)
            prediction_manifest["run_id"] = run.run_id
            manifest_path.write_text(
                json.dumps(prediction_manifest, indent=2, default=json_default),
                encoding="utf-8",
            )
            sync_registered_artifact_metadata(
                version_record,
                artifact_updates={
                    "prediction_manifest.json": {
                        "model_version": str(version_record.version),
                        "run_id": run.run_id,
                    },
                },
            )

    return manifest_path, version_record


def load_scripted_model(model_dir: Path) -> torch.jit.ScriptModule:
    scripted_path = Path(model_dir) / "model_scripted.pt"
    if not scripted_path.exists():
        raise FileNotFoundError(f"TorchScript model not found: {scripted_path}")
    return jit_load(str(scripted_path), map_location="cpu")
