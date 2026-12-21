"""TorchScript LSTM inference.

The tensor passed to the scripted module is the same post-scaling window that
``ml.inference.lstm.run_lstm_forecast`` feeds to ``load_scripted_model``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import torch

import common


def load(artifact_dir: Path) -> tuple[torch.jit.ScriptModule, dict[str, Any]]:
    scripted_path = artifact_dir / "model_scripted.pt"
    manifest_path = artifact_dir / "prediction_manifest.json"
    if not scripted_path.is_file():
        raise FileNotFoundError(f"TorchScript model not found: {scripted_path}")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing prediction manifest: {manifest_path}")
    from ml.prediction.torchscript_compat import jit_load

    scripted = jit_load(str(scripted_path), map_location="cpu")
    scripted.eval()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return scripted, manifest


def predict(
    loaded: tuple[torch.jit.ScriptModule, dict[str, Any]],
    body: dict[str, Any],
) -> list[dict[str, Any]]:
    scripted, manifest = loaded
    features = common.fp32_array(body, "features")
    if features.ndim == 2:
        features = features[None, ...]
    if features.ndim != 3:
        raise ValueError(f"Expected features shape [batch, lookback, n_features], got {tuple(features.shape)}")
    with torch.no_grad():
        forecast = scripted(torch.from_numpy(np.ascontiguousarray(features))).detach().cpu().numpy()
    forecast = np.asarray(forecast, dtype=np.float32)
    summary = {
        "target_columns": list(manifest.get("target_columns") or []),
        "framework": manifest.get("framework", "pytorch"),
        "model_version": manifest.get("model_version"),
        "forecast": forecast.tolist(),
    }
    return [
        common.tensor_output("forecast", forecast),
        common.bytes_output("forecast_json", summary),
    ]
