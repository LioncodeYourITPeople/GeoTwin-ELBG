"""Classification metrics for Random Forest health risk models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

from ml.data.dataset import load_training_dataset
from ml.forest.risk import (
    RISK_LEVEL_NAMES,
    RiskLabelConfig,
    classifier_feature_columns,
    derive_risk_labels,
    label_distribution,
)


def classification_metrics(
    y_true: pd.Series | list[int],
    y_pred: pd.Series | list[int],
    *,
    labels: tuple[int, ...] = tuple(range(len(RISK_LEVEL_NAMES))),
) -> dict[str, Any]:
    """Compute accuracy, per-class precision/recall/F1, and confusion matrix."""
    true = list(y_true)
    pred = list(y_pred)
    if not true:
        return {
            "accuracy": None,
            "precision": {},
            "recall": {},
            "f1": {},
            "macro_f1": None,
            "weighted_f1": None,
            "confusion_matrix": [],
        }

    precision, recall, f1, _ = precision_recall_fscore_support(
        true,
        pred,
        labels=list(labels),
        zero_division=0,
    )
    _, _, macro_f1, _ = precision_recall_fscore_support(
        true,
        pred,
        average="macro",
        zero_division=0,
    )
    _, _, weighted_f1, _ = precision_recall_fscore_support(
        true,
        pred,
        average="weighted",
        zero_division=0,
    )

    per_class = {
        "precision": {
            RISK_LEVEL_NAMES[level]: float(precision[index])
            for index, level in enumerate(labels)
        },
        "recall": {
            RISK_LEVEL_NAMES[level]: float(recall[index])
            for index, level in enumerate(labels)
        },
        "f1": {
            RISK_LEVEL_NAMES[level]: float(f1[index])
            for index, level in enumerate(labels)
        },
    }

    return {
        "accuracy": float(accuracy_score(true, pred)),
        "precision": per_class["precision"],
        "recall": per_class["recall"],
        "f1": per_class["f1"],
        "macro_f1": float(macro_f1),
        "weighted_f1": float(weighted_f1),
        "confusion_matrix": confusion_matrix(
            true,
            pred,
            labels=list(labels),
        ).tolist(),
    }


def feature_importance_dict(
    model: RandomForestClassifier,
    feature_columns: tuple[str, ...],
) -> dict[str, float]:
    importances = model.feature_importances_
    pairs = sorted(
        zip(feature_columns, importances, strict=True),
        key=lambda item: item[1],
        reverse=True,
    )
    return {name: float(value) for name, value in pairs}


def evaluate_split(
    model: RandomForestClassifier,
    frame: pd.DataFrame,
    feature_columns: tuple[str, ...],
    *,
    config: RiskLabelConfig | None = None,
) -> dict[str, Any]:
    if frame.empty:
        return classification_metrics([], [])

    labels = derive_risk_labels(frame, config=config)
    labeled_mask = labels.notna()
    if not labeled_mask.any():
        return classification_metrics([], [])

    labeled_frame = frame.loc[labeled_mask]
    labeled = labels.loc[labeled_mask].astype(int)
    predictions = model.predict(labeled_frame[list(feature_columns)])
    return classification_metrics(labeled, predictions)


def evaluate_random_forest(
    model_dir: Path,
    dataset_dir: Path,
    *,
    config: RiskLabelConfig | None = None,
) -> dict[str, Any]:
    """Evaluate a saved classifier on train/val/test splits."""
    model_path = Path(model_dir) / "model.joblib"
    if not model_path.is_file():
        raise FileNotFoundError(f"Missing model artifact: {model_path}")

    dataset = load_training_dataset(Path(dataset_dir))
    model: RandomForestClassifier = joblib.load(model_path)
    feature_columns = classifier_feature_columns(dataset.feature_columns)

    splits: dict[str, dict[str, Any]] = {}
    for name, frame in (
        ("train", dataset.train),
        ("val", dataset.val),
        ("test", dataset.test),
    ):
        metrics = evaluate_split(
            model,
            frame,
            feature_columns,
            config=config,
        )
        labels = derive_risk_labels(frame, config=config) if not frame.empty else pd.Series(dtype=int)
        splits[name] = {
            "rows": len(frame),
            "label_distribution": label_distribution(labels),
            "metrics": metrics,
        }

    return {
        "task": "health_risk_classification",
        "classes": list(RISK_LEVEL_NAMES),
        "feature_columns": list(feature_columns),
        "splits": splits,
    }
