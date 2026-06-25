"""Controlled model promotion with quality gates and canonical sync."""

from __future__ import annotations

import shutil
from pathlib import Path

from geotwin_paths import lstm_model_dir, processed_dir, random_forest_model_dir
from ml.ops.config import MlOpsSettings, get_mlops_settings
from ml.ops.models import (
    CANONICAL_MODEL_DIRS,
    MODEL_LSTM_FORECAST,
    MODEL_RANDOM_FOREST_RISK,
    ModelStage,
    PromotionResult,
)
from ml.ops.registry import get_model_version
from ml.ops.store import get_store


class PromotionError(RuntimeError):
    """Raised when promotion gates fail or artifacts are missing."""


def _canonical_dir(model_name: str, root: Path | None = None) -> Path:
    subdir = CANONICAL_MODEL_DIRS[model_name]
    return processed_dir(root) / "models" / subdir


def _check_production_gates(
    model_name: str,
    metrics_summary: dict,
    settings: MlOpsSettings,
) -> None:
    if model_name == MODEL_LSTM_FORECAST:
        threshold = settings.lstm_max_val_rmse
        if threshold is None:
            return
        val_rmse = metrics_summary.get("best_val_rmse")
        if val_rmse is None:
            raise PromotionError("LSTM promotion requires best_val_rmse in metrics_summary")
        if float(val_rmse) > threshold:
            raise PromotionError(
                f"LSTM val RMSE {val_rmse:.4f} exceeds threshold {threshold:.4f}",
            )
        return

    if model_name == MODEL_RANDOM_FOREST_RISK:
        threshold = settings.rf_min_val_accuracy
        if threshold is None:
            return
        val_accuracy = metrics_summary.get("val_accuracy")
        if val_accuracy is None:
            raise PromotionError("RF promotion requires val_accuracy in metrics_summary")
        if float(val_accuracy) < threshold:
            raise PromotionError(
                f"RF val accuracy {val_accuracy:.4f} below threshold {threshold:.4f}",
            )
        return

    raise PromotionError(f"Unknown model for promotion gates: {model_name}")


def sync_to_canonical(model_name: str, artifact_dir: Path, root: Path | None = None) -> Path:
    """Copy registered artifacts into the canonical production model directory."""
    canonical = _canonical_dir(model_name, root)
    artifact_dir = Path(artifact_dir)
    if not artifact_dir.exists():
        raise PromotionError(f"Registered artifact dir not found: {artifact_dir}")

    if canonical.exists():
        shutil.rmtree(canonical)
    canonical.mkdir(parents=True, exist_ok=True)

    for path in artifact_dir.iterdir():
        if path.is_file():
            shutil.copy2(path, canonical / path.name)
    return canonical


def promote_model_version(
    model_name: str,
    version: int,
    stage: ModelStage,
    *,
    promoted_by: str | None = None,
    skip_gates: bool = False,
    settings: MlOpsSettings | None = None,
    root: Path | None = None,
) -> PromotionResult:
    """Promote a registered model version to staging or production."""
    resolved = settings or get_mlops_settings()
    if not resolved.enabled:
        raise PromotionError("MLOps registry is disabled")

    record = get_model_version(model_name, version, resolved)
    if record is None:
        raise PromotionError(f"Model version not found: {model_name} v{version}")

    if stage == ModelStage.PRODUCTION and not skip_gates:
        _check_production_gates(model_name, record.metrics_summary, resolved)

    updated = get_store(resolved).set_model_stage(
        model_name,
        version,
        stage,
        promoted_by=promoted_by,
    )

    canonical_dir: Path | None = None
    if stage == ModelStage.PRODUCTION:
        canonical_dir = sync_to_canonical(
            model_name,
            Path(updated.artifact_dir),
            root=root,
        )

    return PromotionResult(
        model_name=model_name,
        version=version,
        stage=stage,
        artifact_dir=updated.artifact_dir,
        canonical_dir=str(canonical_dir) if canonical_dir else None,
    )


def canonical_model_dir(model_name: str, root: Path | None = None) -> Path:
    if model_name == MODEL_LSTM_FORECAST:
        return lstm_model_dir(root)
    if model_name == MODEL_RANDOM_FOREST_RISK:
        return random_forest_model_dir(root)
    return _canonical_dir(model_name, root)
