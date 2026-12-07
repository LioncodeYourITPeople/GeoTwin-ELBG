"""Joblib classifier inference for a KServe custom model."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib

import common


def load(artifact_dir: Path) -> tuple[Any, tuple[str, ...]]:
    model_path = artifact_dir / "model.joblib"
    metrics_path = artifact_dir / "metrics.json"
    if not model_path.is_file():
        raise FileNotFoundError(f"Missing model artifact: {model_path}")
    if not metrics_path.is_file():
        raise FileNotFoundError(f"Missing feature metadata: {metrics_path}")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    columns = tuple(metrics.get("feature_columns") or [])
    if not columns:
        raise ValueError("metrics.json is missing feature_columns")
    return joblib.load(model_path), columns


def predict(loaded: tuple[Any, tuple[str, ...]], body: dict[str, Any]) -> list[dict[str, Any]]:
    model, columns = loaded
    records = common.records_from_body(body)
    return common.classifier_outputs(model, records, columns)
