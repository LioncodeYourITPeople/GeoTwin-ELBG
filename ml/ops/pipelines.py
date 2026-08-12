"""High-level training pipelines with MLOps tracking and registration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ml.forest.train import TrainConfig, TrainResult, train_random_forest
from ml.ops.lineage import dataset_manifest_hash, git_commit
from ml.ops.models import (
    EXPERIMENT_LSTM_FORECAST,
    EXPERIMENT_RANDOM_FOREST_RISK,
    MODEL_LSTM_FORECAST,
    MODEL_RANDOM_FOREST_RISK,
    ModelVersionRecord,
)
from ml.ops.registry import register_model_version, sync_registered_artifact_metadata
from ml.ops.tracking import RunContext, start_run
from ml.prediction.backtest import evaluate_lstm
from ml.prediction.config import DatasetPaths, LstmConfig, TuneConfig
from ml.prediction.export import export_model_bundle
from ml.prediction.train import TrainResult as LstmTrainResult, train_lstm
from ml.prediction.tune import tune_lstm


@dataclass
class LstmPipelineResult:
    train_result: LstmTrainResult
    run_id: str
    model_version: int
    evaluation_report: dict[str, Any]


@dataclass
class LstmTunePipelineResult:
    best_config: LstmConfig
    tuning_results: dict[str, Any]
    run_id: str
    model_version: int
    evaluation_report: dict[str, Any]


@dataclass
class RandomForestPipelineResult:
    train_result: TrainResult
    run_id: str
    model_version: int


def _lstm_run_tags(paths: DatasetPaths) -> dict[str, str]:
    tags = {"git_commit": git_commit() or "unknown"}
    manifest_hash = dataset_manifest_hash(paths.manifest_path)
    if manifest_hash:
        tags["dataset_hash"] = manifest_hash
    return tags


def _lstm_artifact_names() -> list[str]:
    return [
        "best_model.pt",
        "training_meta.json",
        "model.pt",
        "model_scripted.pt",
        "scaler.joblib",
        "prediction_manifest.json",
        "shap_background.npy",
    ]


def _rf_artifact_names() -> list[str]:
    return ["model.joblib", "metrics.json"]


def train_lstm_pipeline(
    paths: DatasetPaths,
    config: LstmConfig,
    *,
    output_dir: Path,
    run_name: str | None = None,
) -> LstmPipelineResult:
    """Train, evaluate, export, and register an LSTM model with MLOps tracking."""
    name = run_name or f"train-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
    with start_run(
        EXPERIMENT_LSTM_FORECAST,
        run_name=name,
        tags=_lstm_run_tags(paths),
    ) as run:
        return _train_lstm_in_run(paths, config, output_dir=output_dir, run=run)


def _train_lstm_in_run(
    paths: DatasetPaths,
    config: LstmConfig,
    *,
    output_dir: Path,
    run: RunContext,
) -> LstmPipelineResult:
    from dataclasses import asdict

    run.log_params(asdict(config))
    result = train_lstm(paths, config, output_dir=output_dir, run=run)
    eval_report = evaluate_lstm(paths, output_dir, config)
    _, version_record = export_model_bundle(
        paths,
        output_dir,
        output_dir=output_dir,
        evaluation_report=eval_report,
        run=run,
    )
    run.log_metrics({"best_val_rmse": result.best_val_rmse})
    run.log_artifacts(output_dir, names=_lstm_artifact_names())
    return LstmPipelineResult(
        train_result=result,
        run_id=run.run_id,
        model_version=version_record.version if version_record else 0,
        evaluation_report=eval_report,
    )


def tune_lstm_pipeline(
    paths: DatasetPaths,
    base_config: LstmConfig,
    tune_config: TuneConfig,
    *,
    output_dir: Path,
    run_name: str | None = None,
) -> LstmTunePipelineResult:
    """Hyperparameter search with a parent MLOps run."""
    name = run_name or f"tune-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
    with start_run(
        EXPERIMENT_LSTM_FORECAST,
        run_name=name,
        tags=_lstm_run_tags(paths),
    ) as parent_run:
        from dataclasses import asdict

        parent_run.log_params(asdict(base_config))
        best_config, tuning_results = tune_lstm(
            paths,
            base_config,
            tune_config,
            output_dir=output_dir,
            parent_run=parent_run,
        )
        eval_report = evaluate_lstm(paths, output_dir, best_config)
        _, version_record = export_model_bundle(
            paths,
            output_dir,
            output_dir=output_dir,
            evaluation_report=eval_report,
            run=parent_run,
        )
        parent_run.log_metrics(
            {
                "best_val_rmse": float(tuning_results.get("best_val_rmse") or 0.0),
            },
        )
        parent_run.log_artifact(output_dir / "tuning_results.json")
        parent_run.log_artifacts(output_dir, names=_lstm_artifact_names())
        return LstmTunePipelineResult(
            best_config=best_config,
            tuning_results=tuning_results,
            run_id=parent_run.run_id,
            model_version=version_record.version if version_record else 0,
            evaluation_report=eval_report,
        )


def train_random_forest_pipeline(
    config: TrainConfig,
    *,
    run_name: str | None = None,
) -> RandomForestPipelineResult:
    """Train and register a Random Forest model with MLOps tracking."""
    name = run_name or f"train-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
    manifest_path = config.dataset_dir / "dataset_manifest.json"
    tags = {"git_commit": git_commit() or "unknown"}
    manifest_hash = dataset_manifest_hash(manifest_path)
    if manifest_hash:
        tags["dataset_hash"] = manifest_hash

    with start_run(EXPERIMENT_RANDOM_FOREST_RISK, run_name=name, tags=tags) as run:
        from dataclasses import asdict

        run.log_params(
            {
                "n_estimators": config.n_estimators,
                "max_depth": config.max_depth,
                "random_state": config.random_state,
                "dataset_dir": str(config.dataset_dir),
            },
        )
        result = train_random_forest(config, run=run)
        version_record = register_model_version(
            MODEL_RANDOM_FOREST_RISK,
            run.run_id,
            source_dir=result.output_dir,
            metrics_summary={
                "val_accuracy": result.val_accuracy,
                "train_accuracy": result.train_accuracy,
            },
            manifest={
                "model_type": "random_forest_classifier",
                "dataset_dir": str(config.dataset_dir),
                "feature_importance": result.feature_importance,
            },
            artifact_names=_rf_artifact_names(),
        )
        if version_record.version > 0:
            sync_registered_artifact_metadata(
                version_record,
                artifact_updates={
                    "metrics.json": {
                        "model_version": str(version_record.version),
                        "run_id": run.run_id,
                    },
                },
            )
        if result.val_accuracy is not None:
            run.log_metrics({"val_accuracy": float(result.val_accuracy)})
        run.log_artifacts(result.output_dir, names=_rf_artifact_names())
        return RandomForestPipelineResult(
            train_result=result,
            run_id=run.run_id,
            model_version=version_record.version if version_record else 0,
        )
