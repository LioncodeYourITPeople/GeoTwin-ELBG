"""Train a Random Forest regressor on exported training datasets."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.multioutput import MultiOutputRegressor

from ml.data.dataset import TrainingDataset, load_training_dataset

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TrainConfig:
    dataset_dir: Path
    output_dir: Path
    n_estimators: int = 200
    max_depth: int | None = 12
    random_state: int = 42


@dataclass
class TrainResult:
    output_dir: Path
    model_path: Path
    metrics_path: Path
    train_mae: dict[str, float]
    val_mae: dict[str, float]
    val_r2: dict[str, float]


class TrainError(RuntimeError):
    """Raised when model training cannot complete."""


def _evaluate(
    model: MultiOutputRegressor,
    frame: pd.DataFrame,
    feature_columns: tuple[str, ...],
    target_columns: tuple[str, ...],
) -> tuple[dict[str, float], dict[str, float]]:
    if frame.empty:
        return {}, {}

    predictions = model.predict(frame[list(feature_columns)])
    pred_frame = pd.DataFrame(predictions, columns=list(target_columns), index=frame.index)
    mae = {
        column: float(mean_absolute_error(frame[column], pred_frame[column]))
        for column in target_columns
    }
    r2 = {
        column: float(r2_score(frame[column], pred_frame[column]))
        for column in target_columns
    }
    return mae, r2


def train_random_forest(config: TrainConfig) -> TrainResult:
    """Fit a multi-output Random Forest on exported parquet splits."""
    dataset = load_training_dataset(config.dataset_dir)
    if dataset.train.empty:
        raise TrainError("Training split is empty")

    missing_features = [
        col for col in dataset.feature_columns if col not in dataset.train.columns
    ]
    if missing_features:
        raise TrainError(
            f"Feature columns missing from train split: {', '.join(missing_features)}",
        )

    estimator = RandomForestRegressor(
        n_estimators=config.n_estimators,
        max_depth=config.max_depth,
        random_state=config.random_state,
        n_jobs=-1,
    )
    model = MultiOutputRegressor(estimator)
    model.fit(
        dataset.train[list(dataset.feature_columns)],
        dataset.train[list(dataset.target_columns)],
    )

    train_mae, _ = _evaluate(
        model,
        dataset.train,
        dataset.feature_columns,
        dataset.target_columns,
    )
    val_mae, val_r2 = _evaluate(
        model,
        dataset.val,
        dataset.feature_columns,
        dataset.target_columns,
    )

    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / "model.joblib"
    joblib.dump(model, model_path)

    metrics = {
        "dataset_dir": str(config.dataset_dir),
        "feature_columns": list(dataset.feature_columns),
        "target_columns": list(dataset.target_columns),
        "train_rows": len(dataset.train),
        "val_rows": len(dataset.val),
        "test_rows": len(dataset.test),
        "train_mae": train_mae,
        "val_mae": val_mae,
        "val_r2": val_r2,
        "model": {
            "type": "RandomForestRegressor",
            "n_estimators": config.n_estimators,
            "max_depth": config.max_depth,
            "random_state": config.random_state,
        },
    }
    metrics_path = output_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    logger.info("Model saved to %s", model_path)
    return TrainResult(
        output_dir=output_dir,
        model_path=model_path,
        metrics_path=metrics_path,
        train_mae=train_mae,
        val_mae=val_mae,
        val_r2=val_r2,
    )
