"""Live enrichment for DCAT model card metadata."""

from __future__ import annotations

import json
import logging
from copy import deepcopy
from pathlib import Path
from typing import Any

from geotwin_paths import lstm_model_dir, ml_dir, random_forest_model_dir, relative_path
from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK
from ml.ops.registry import get_production_version, list_model_versions

logger = logging.getLogger(__name__)

_DATASET_REGISTRY_NAMES: dict[str, str] = {
    "geotwin-model-card-lstm": MODEL_LSTM_FORECAST,
    "geotwin-model-card-rf-risk": MODEL_RANDOM_FOREST_RISK,
}

_CANONICAL_MODEL_DIRS: dict[str, Path] = {
    MODEL_LSTM_FORECAST: lstm_model_dir(),
    MODEL_RANDOM_FOREST_RISK: random_forest_model_dir(),
}


def _artifact_metrics(model_name: str) -> dict[str, Any]:
    model_dir = _CANONICAL_MODEL_DIRS.get(model_name)
    if model_dir is None or not model_dir.is_dir():
        return {}

    if model_name == MODEL_LSTM_FORECAST:
        eval_path = model_dir / "evaluation_report.json"
        if eval_path.is_file():
            report = json.loads(eval_path.read_text(encoding="utf-8"))
            metrics = report.get("metrics", {})
            payload: dict[str, Any] = {"evaluation": metrics}
            if report.get("n_origins") is not None:
                payload["n_origins"] = report["n_origins"]
            if report.get("pilot_cases"):
                payload["pilot_cases"] = report["pilot_cases"]
            return payload
        meta_path = model_dir / "training_meta.json"
        if meta_path.is_file():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            return {"best_val_rmse": meta.get("best_val_rmse")}

    if model_name == MODEL_RANDOM_FOREST_RISK:
        metrics_path = model_dir / "metrics.json"
        if metrics_path.is_file():
            return json.loads(metrics_path.read_text(encoding="utf-8"))

    return {}


def _registry_metrics(model_name: str) -> dict[str, Any]:
    production = get_production_version(model_name)
    if production is None:
        versions = list_model_versions(model_name, limit=1)
        production = versions[0] if versions else None
    if production is None:
        return {}

    payload: dict[str, Any] = {
        "registry_version": production.version,
        "registry_stage": production.stage.value,
    }
    if production.metrics_summary:
        payload["registry_metrics"] = production.metrics_summary
    return payload


def _fairness_summary() -> dict[str, Any]:
    """Load latest fairness report summary if available."""
    fairness_path = ml_dir() / "fairness-reports" / "fairness_report_latest.json"
    if not fairness_path.is_file():
        return {}
    try:
        report = json.loads(fairness_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    flags = report.get("flags", [])
    vuln = report.get("vulnerability_coverage", {})
    return {
        "fairness_report": relative_path(fairness_path),
        "fairness_flags": len(flags),
        "fairness_scope": report.get("scope", []),
        "vulnerability_facilities_total": vuln.get("total_facilities", 0),
    }


def enrich_model_card(dataset_id: str, base: dict[str, Any] | None) -> dict[str, Any] | None:
    """Merge static manifest model-card fields with registry and on-disk metrics."""
    if base is None:
        return None

    card = deepcopy(base)
    model_name = _DATASET_REGISTRY_NAMES.get(dataset_id)
    if not model_name:
        return card

    try:
        live_metrics: dict[str, Any] = {}
        artifact = _artifact_metrics(model_name)
        registry = _registry_metrics(model_name)
        if artifact:
            live_metrics["artifact"] = artifact
        if registry:
            live_metrics.update(registry)

        if not live_metrics:
            return card

        fairness = _fairness_summary()
        if fairness:
            live_metrics["fairness"] = fairness

        static_metrics = card.get("metrics")
        if isinstance(static_metrics, dict):
            note = static_metrics.get("note")
            card["metrics"] = {**static_metrics, **live_metrics}
            if note and "note" not in live_metrics:
                card["metrics"]["note"] = note
        else:
            card["metrics"] = live_metrics
    except Exception:
        # Optional live enrichment must never break the public catalog.
        logger.exception(
            "model card live enrichment failed for %s; returning static card",
            dataset_id,
        )
        return card

    return card
