"""Train a Random Forest classifier for health risk levels."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from ml.data.dataset import TrainingDataset, load_training_dataset
from ml.forest.evaluate import evaluate_split, feature_importance_dict
from ml.forest.risk import (
    RISK_LEVEL_NAMES,
    RiskLabelConfig,
    classifier_feature_columns,
    derive_risk_labels,
    label_distribution,
)

from ml.forest.validate import check_training_quality

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from ml.ops.tracking import RunContext


@dataclass(frozen=True, slots=True)
class TrainConfig:
    dataset_dir: Path
    output_dir: Path
    n_estimators: int = 200
    max_depth: int | None = 12
    random_state: int = 42
    risk_config: RiskLabelConfig | None = None


@dataclass
class TrainResult:
    output_dir: Path
    model_path: Path
    metrics_path: Path
    train_accuracy: float | None
    val_accuracy: float | None
    val_metrics: dict[str, Any]
    feature_importance: dict[str, float]
    label_distribution: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class TrainError(RuntimeError):
    """Raised when model training cannot complete."""


def _prepare_features(
    dataset: TrainingDataset,
) -> tuple[tuple[str, ...], list[str]]:
    feature_columns = classifier_feature_columns(dataset.feature_columns)
    missing_features = [
        col for col in feature_columns if col not in dataset.train.columns
    ]
    if missing_features:
        raise TrainError(
            f"Feature columns missing from train split: {', '.join(missing_features)}",
        )
    if not feature_columns:
        raise TrainError("No classifier feature columns available after pollutant exclusion")
    return feature_columns, missing_features


def train_random_forest(
    config: TrainConfig,
    *,
    run: RunContext | None = None,
) -> TrainResult:
    """Fit a Random Forest classifier on rule-derived health risk labels."""
    dataset = load_training_dataset(config.dataset_dir)
    if dataset.train.empty:
        raise TrainError("Training split is empty")

    risk_config = config.risk_config or RiskLabelConfig()
    feature_columns, _ = _prepare_features(dataset)

    train_labels = derive_risk_labels(dataset.train, config=risk_config)
    labeled_mask = train_labels.notna()
    dropped = int((~labeled_mask).sum())
    if dropped:
        logger.warning(
            "Dropping %s training rows with missing PM2.5 and NO₂ (no risk label)",
            dropped,
        )
    train_frame = dataset.train.loc[labeled_mask]
    train_labels = train_labels.loc[labeled_mask].astype(int)
    if train_frame.empty:
        raise TrainError("No training rows remain after dropping unlabeled observations")
    if train_labels.nunique() < 2:
        raise TrainError("Training labels contain fewer than two risk classes")

    quality_warnings = check_training_quality(
        dataset.train,
        derive_risk_labels(dataset.train, config=risk_config),
        manifest=dataset.manifest,
    )
    for message in quality_warnings:
        logger.warning("%s", message)

    model = RandomForestClassifier(
        n_estimators=config.n_estimators,
        max_depth=config.max_depth,
        random_state=config.random_state,
        class_weight="balanced",
        n_jobs=-1,
    )
    model.fit(
        train_frame[list(feature_columns)],
        train_labels,
    )

    train_metrics = evaluate_split(
        model,
        train_frame,
        feature_columns,
        config=risk_config,
    )
    val_metrics = evaluate_split(
        model,
        dataset.val,
        feature_columns,
        config=risk_config,
    )
    importance = feature_importance_dict(model, feature_columns)

    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / "model.joblib"
    joblib.dump(model, model_path)

    metrics = {
        "task": "health_risk_classification",
        "dataset_dir": str(config.dataset_dir),
        "classes": list(RISK_LEVEL_NAMES),
        "feature_columns": list(feature_columns),
        "excluded_classifier_columns": [
            col for col in dataset.feature_columns if col not in feature_columns
        ],
        "train_rows": len(train_frame),
        "train_rows_dropped_unlabeled": dropped,
        "val_rows": len(dataset.val),
        "test_rows": len(dataset.test),
        "label_distribution": {
            "train": label_distribution(train_labels),
            "val": label_distribution(
                derive_risk_labels(dataset.val, config=risk_config),
            ),
        },
        "train_metrics": train_metrics,
        "val_metrics": val_metrics,
        "val_accuracy": val_metrics.get("accuracy"),
        "val_precision": val_metrics.get("precision"),
        "val_recall": val_metrics.get("recall"),
        "val_f1": val_metrics.get("f1"),
        "confusion_matrix": val_metrics.get("confusion_matrix"),
        "feature_importance": importance,
        "warnings": quality_warnings,
        "model": {
            "type": "RandomForestClassifier",
            "n_estimators": config.n_estimators,
            "max_depth": config.max_depth,
            "random_state": config.random_state,
            "class_weight": "balanced",
        },
    }
    metrics_path = output_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    if run is not None:
        if val_metrics.get("accuracy") is not None:
            run.log_metrics({"val_accuracy": float(val_metrics["accuracy"])})
        if train_metrics.get("accuracy") is not None:
            run.log_metrics({"train_accuracy": float(train_metrics["accuracy"])})

    logger.info("Model saved to %s", model_path)
    return TrainResult(
        output_dir=output_dir,
        model_path=model_path,
        metrics_path=metrics_path,
        train_accuracy=train_metrics.get("accuracy"),
        val_accuracy=val_metrics.get("accuracy"),
        val_metrics=val_metrics,
        feature_importance=importance,
        label_distribution=label_distribution(train_labels),
        warnings=quality_warnings,
    )
