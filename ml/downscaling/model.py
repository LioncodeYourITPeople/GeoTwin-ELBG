"""Residual downscaling model (CAMS baseline + neighbourhood covariates)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS
from ml.downscaling.features import FEATURE_COLUMNS


@dataclass
class DownscaleModelResult:
    model_path: Path
    feature_columns: tuple[str, ...]
    pollutants: tuple[str, ...]
    metrics: dict[str, Any]
    n_training_rows: int


def _feature_matrix(frame: pd.DataFrame, feature_columns: tuple[str, ...]) -> np.ndarray:
    missing = [col for col in feature_columns if col not in frame.columns]
    if missing:
        raise ValueError(f"Missing feature columns: {', '.join(missing)}")
    return (
        frame[list(feature_columns)]
        .apply(pd.to_numeric, errors="coerce")
        .fillna(0.0)
        .to_numpy(dtype=np.float64)
    )


def train_residual_models(
    training_frame: pd.DataFrame,
    *,
    feature_columns: tuple[str, ...] = FEATURE_COLUMNS,
    pollutants: tuple[str, ...] = PRIMARY_POLLUTANT_COLUMNS,
    output_dir: Path,
    random_seed: int = 42,
) -> DownscaleModelResult:
    """Train one Ridge residual model per pollutant: y - cams_baseline ~ features."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    models: dict[str, Pipeline] = {}
    metrics: dict[str, Any] = {}
    total_rows = 0

    for pollutant in pollutants:
        subset = training_frame[training_frame["pollutant"] == pollutant].copy()
        if subset.empty:
            raise ValueError(f"No training rows for pollutant={pollutant}")
        if "cams_baseline" not in subset.columns or "value" not in subset.columns:
            raise ValueError("training_frame must include value and cams_baseline")

        residual = subset["value"].astype(float) - subset["cams_baseline"].astype(float)
        x = _feature_matrix(subset, feature_columns)
        model = Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                ("ridge", Ridge(alpha=1.0)),
            ],
        )
        model.fit(x, residual.to_numpy(dtype=np.float64))
        pred = model.predict(x)
        err = residual.to_numpy(dtype=np.float64) - pred
        metrics[pollutant] = {
            "n": int(len(subset)),
            "residual_rmse": float(np.sqrt(np.mean(err**2))),
            "residual_mae": float(np.mean(np.abs(err))),
        }
        models[pollutant] = model
        total_rows += len(subset)

    model_path = output_dir / "residual_models.joblib"
    joblib.dump(
        {
            "models": models,
            "feature_columns": list(feature_columns),
            "pollutants": list(pollutants),
            "metrics": metrics,
        },
        model_path,
    )
    return DownscaleModelResult(
        model_path=model_path,
        feature_columns=feature_columns,
        pollutants=pollutants,
        metrics=metrics,
        n_training_rows=total_rows,
    )


def load_residual_models(model_path: Path) -> dict[str, Any]:
    return joblib.load(Path(model_path))


def predict_residuals(
    bundle: dict[str, Any],
    feature_frame: pd.DataFrame,
    *,
    pollutant: str,
) -> np.ndarray:
    models: dict[str, Pipeline] = bundle["models"]
    if pollutant not in models:
        raise KeyError(f"No residual model for pollutant={pollutant}")
    feature_columns = tuple(bundle["feature_columns"])
    x = _feature_matrix(feature_frame, feature_columns)
    return np.asarray(models[pollutant].predict(x), dtype=np.float64)
