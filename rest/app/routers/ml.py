"""Machine learning batch job routes."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases, intersect_pilot_cases
from geotwin_paths import (
    lstm_model_dir,
    random_forest_model_dir,
    relative_path,
    relativize_paths,
    training_dataset_dir,
)
from ml.data.builder import build_training_dataset
from ml.data.config import DatasetBuildConfig, QualityGates, default_date_range
from ml.fastapi import ml_http_exception
from ml.forest.evaluate import evaluate_random_forest
from ml.forest.score import ScoreConfig, score_random_forest
from ml.forest.train import TrainConfig
from ml.ops.models import ModelStage
from ml.ops.pipelines import (
    train_lstm_pipeline,
    train_random_forest_pipeline,
    tune_lstm_pipeline,
)
from ml.ops.promotion import promote_model_version
from ml.ops.registry import list_model_versions
from ml.ops.tracking import (
    get_run,
    list_runs,
    run_metric_history,
    summarize_run_metrics,
)
from ml.prediction.backtest import (
    backtest_lstm,
    evaluate_lstm,
    write_evaluation_report,
)
from ml.prediction.config import LstmConfig, TuneConfig
from ml.prediction.io import resolve_dataset_paths
from ml.inference.config import InferenceConfig
from ml.inference.orchestrator import inference_status, run_inference_pipeline
from ml.inference.runs import get_inference_run, list_inference_runs

from app.dependencies.roles import RequireAdmin, RequireAuthenticated
from app.schemas.jobs import JobEnqueueResponse
from app.schemas.ml import (
    ArtifactStatusResponse,
    BacktestLstmResponse,
    BuildDatasetRequest,
    BuildDatasetResponse,
    ClusterVulensRequest,
    ClusterVulensResponse,
    EvaluateLstmResponse,
    EvaluateRandomForestResponse,
    InferenceRunDetailResponse,
    InferenceRunListResponse,
    InferenceRunRequest,
    InferenceRunResponse,
    InferenceStatusResponse,
    LstmConfigRequest,
    LstmPathsRequest,
    LstmTuneRequest,
    MlJobInfo,
    MlJobListResponse,
    MlRunDetailResponse,
    MlRunListResponse,
    MlRunResponse,
    ModelVersionListResponse,
    ModelVersionResponse,
    PromoteModelRequest,
    PromoteModelResponse,
    RandomForestPathsRequest,
    ScoreRandomForestRequest,
    ScoreRandomForestResponse,
    TrainLstmRequest,
    TrainLstmResponse,
    TrainRandomForestRequest,
    TrainRandomForestResponse,
    TuneLstmResponse,
)
from tasks.ml import run_ml_action

router = APIRouter(prefix="/ml", tags=["ml"])


async def _enqueue_ml(
    action: str,
    payload: dict[str, Any],
    *,
    pilot_cases: tuple[str, ...] | None = None,
) -> JobEnqueueResponse:
    job_id = await run_ml_action.defer_async(
        action=action,
        payload=payload,
        pilot_cases=list(pilot_cases) if pilot_cases is not None else None,
    )
    return JobEnqueueResponse(job_id=job_id, task="ml:run_ml_action", action=action)

_ML_JOBS: tuple[MlJobInfo, ...] = (
    MlJobInfo(
        id="build-dataset",
        name="Build training dataset",
        description="Assemble unified training parquet splits from ingested sources",
        method="POST",
        path="/api/ml/datasets/build",
    ),
    MlJobInfo(
        id="train-lstm",
        name="Train LSTM forecaster",
        description="Train encoder-decoder LSTM, evaluate, and export model bundle",
        method="POST",
        path="/api/ml/models/lstm/train",
    ),
    MlJobInfo(
        id="tune-lstm",
        name="Tune LSTM hyperparameters",
        description="Grid search LSTM hyperparameters, then evaluate and export",
        method="POST",
        path="/api/ml/models/lstm/tune",
    ),
    MlJobInfo(
        id="evaluate-lstm",
        name="Evaluate LSTM",
        description="Evaluate a trained LSTM on train/val/test splits",
        method="POST",
        path="/api/ml/models/lstm/evaluate",
    ),
    MlJobInfo(
        id="backtest-lstm",
        name="Backtest LSTM",
        description="Rolling-origin backtest on the held-out test split",
        method="POST",
        path="/api/ml/models/lstm/backtest",
    ),
    MlJobInfo(
        id="train-random-forest",
        name="Train Random Forest risk classifier",
        description="Fit a health risk classifier on rule-derived labels from exported parquet splits",
        method="POST",
        path="/api/ml/models/random-forest/train",
    ),
    MlJobInfo(
        id="evaluate-random-forest",
        name="Evaluate Random Forest risk classifier",
        description="Evaluate a trained classifier on train/val/test splits",
        method="POST",
        path="/api/ml/models/random-forest/evaluate",
    ),
    MlJobInfo(
        id="score-random-forest",
        name="Score Random Forest red zones",
        description="Score risk levels and export red_zones.geojson for high-risk alerts",
        method="POST",
        path="/api/ml/models/random-forest/score",
    ),
    MlJobInfo(
        id="cluster-vulens",
        name="Cluster neighbourhoods with VuLens",
        description="Send neighbourhood cells to VuLens and save the cluster GeoJSON",
        method="POST",
        path="/api/ml/models/vulens/cluster",
    ),
    MlJobInfo(
        id="run-inference",
        name="Run ML inference pipeline",
        description="Execute LSTM forecast and RF risk scoring, optionally publish to Scorpio",
        method="POST",
        path="/api/ml/inference/run",
    ),
    MlJobInfo(
        id="inference-forecast",
        name="Run LSTM forecast inference",
        description="Execute LSTM forecast inference and optionally publish to Scorpio",
        method="POST",
        path="/api/ml/inference/forecast",
    ),
    MlJobInfo(
        id="inference-score",
        name="Run RF risk scoring inference",
        description="Execute RF risk scoring and optionally publish to Scorpio",
        method="POST",
        path="/api/ml/inference/score",
    ),
)


def _ensure_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _lstm_config(request: LstmConfigRequest) -> LstmConfig:
    return LstmConfig(
        lookback_steps=request.lookback_steps,
        forecast_steps=request.forecast_steps,
        encoder_layers=request.encoder_layers,
        decoder_layers=request.decoder_layers,
        hidden_units=request.hidden_units,
        learning_rate=request.learning_rate,
        batch_size=request.batch_size,
        max_epochs=request.max_epochs,
        patience=request.patience,
        seed=request.seed,
    )


def _read_json_artifact(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Artifact not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _artifact_status(path: Path) -> ArtifactStatusResponse:
    if not path.exists():
        return ArtifactStatusResponse(
            path=relative_path(path),
            exists=False,
        )
    return ArtifactStatusResponse(
        path=relative_path(path),
        exists=True,
        data=relativize_paths(_read_json_artifact(path)),
    )


async def _run_in_thread(func, *args, **kwargs):
    try:
        return await asyncio.to_thread(func, *args, **kwargs)
    except Exception as exc:
        raise ml_http_exception(exc) from exc


def _scoped_pilot_cases(user: User, requested: list[str] | None) -> tuple[str, ...]:
    try:
        return intersect_pilot_cases(requested, allowed_pilot_cases(user))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


def _run_build_dataset(
    request: BuildDatasetRequest,
    *,
    pilot_cases: tuple[str, ...],
) -> BuildDatasetResponse:
    start, end = default_date_range()
    if request.start is not None:
        start = _ensure_utc(request.start)
    if request.end is not None:
        end = _ensure_utc(request.end)

    output_dir = Path(request.output_dir or training_dataset_dir())
    config = DatasetBuildConfig(
        start=start,
        end=end,
        output_dir=output_dir,
        pilot_cases=pilot_cases,
        freq=request.freq,
        cache_dir=Path(request.cache_dir),
        drop_rows_without_weather=request.drop_rows_without_weather,
        quality_gates=QualityGates.strict() if request.strict_quality else QualityGates(),
    )
    result = build_training_dataset(config)
    return BuildDatasetResponse(
        train_rows=result.train_rows,
        val_rows=result.val_rows,
        test_rows=result.test_rows,
        output_dir=relative_path(result.output_dir),
        manifest_path=relative_path(result.manifest_path),
        warnings=result.warnings,
    )


def _run_train_lstm(request: TrainLstmRequest) -> TrainLstmResponse:
    config = _lstm_config(request)
    dataset_dir = Path(request.dataset_dir or training_dataset_dir())
    output_dir = Path(request.output_dir or lstm_model_dir())
    paths = resolve_dataset_paths(dataset_dir)

    pipeline = train_lstm_pipeline(paths, config, output_dir=output_dir)
    result = pipeline.train_result
    return TrainLstmResponse(
        epochs_run=result.epochs_run,
        best_val_rmse=result.best_val_rmse,
        best_checkpoint=relative_path(result.best_checkpoint),
        output_dir=relative_path(result.output_dir),
        warnings=result.warnings,
        run_id=pipeline.run_id,
        model_version=pipeline.model_version,
    )


def _run_tune_lstm(request: LstmTuneRequest) -> TuneLstmResponse:
    dataset_dir = Path(request.dataset_dir or training_dataset_dir())
    output_dir = Path(request.output_dir or lstm_model_dir())
    paths = resolve_dataset_paths(dataset_dir)
    base_config = _lstm_config(request)
    tune_config = TuneConfig(
        max_epochs=request.tune_epochs,
        patience=request.tune_patience,
    )

    pipeline = tune_lstm_pipeline(
        paths,
        base_config,
        tune_config,
        output_dir=output_dir,
    )
    return TuneLstmResponse(
        best_val_rmse=pipeline.tuning_results.get("best_val_rmse"),
        output_dir=relative_path(output_dir),
        tuning_results=relativize_paths(pipeline.tuning_results),
        run_id=pipeline.run_id,
        model_version=pipeline.model_version,
    )


def _run_evaluate_lstm(request: LstmPathsRequest) -> EvaluateLstmResponse:
    dataset_dir = Path(request.dataset_dir or training_dataset_dir())
    model_dir = Path(request.model_dir or lstm_model_dir())
    paths = resolve_dataset_paths(dataset_dir)
    report = evaluate_lstm(paths, model_dir)
    report_path = write_evaluation_report(
        report,
        model_dir / "evaluation_report.json",
    )
    return EvaluateLstmResponse(
        report_path=relative_path(report_path),
        report=relativize_paths(report),
    )


def _run_backtest_lstm(request: LstmPathsRequest) -> BacktestLstmResponse:
    dataset_dir = Path(request.dataset_dir or training_dataset_dir())
    model_dir = Path(request.model_dir or lstm_model_dir())
    paths = resolve_dataset_paths(dataset_dir)
    report = backtest_lstm(paths, model_dir)
    report_path = write_evaluation_report(
        report,
        model_dir / "backtest_report.json",
    )
    return BacktestLstmResponse(
        report_path=relative_path(report_path),
        report=relativize_paths(report),
    )


def _run_train_random_forest(request: TrainRandomForestRequest) -> TrainRandomForestResponse:
    dataset_dir = Path(request.dataset_dir or training_dataset_dir())
    output_dir = Path(request.output_dir or random_forest_model_dir())
    config = TrainConfig(
        dataset_dir=dataset_dir,
        output_dir=output_dir,
        n_estimators=request.n_estimators,
        max_depth=request.max_depth,
        random_state=request.random_state,
    )
    pipeline = train_random_forest_pipeline(config)
    result = pipeline.train_result
    return TrainRandomForestResponse(
        output_dir=relative_path(result.output_dir),
        model_path=relative_path(result.model_path),
        metrics_path=relative_path(result.metrics_path),
        train_accuracy=result.train_accuracy,
        val_accuracy=result.val_accuracy,
        val_metrics=result.val_metrics,
        feature_importance=result.feature_importance,
        run_id=pipeline.run_id,
        model_version=pipeline.model_version,
    )


def _run_evaluate_random_forest(
    request: RandomForestPathsRequest,
) -> EvaluateRandomForestResponse:
    dataset_dir = Path(request.dataset_dir or training_dataset_dir())
    model_dir = Path(request.model_dir or random_forest_model_dir())
    report = evaluate_random_forest(model_dir, dataset_dir)
    report_path = model_dir / "evaluation_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return EvaluateRandomForestResponse(
        report_path=relative_path(report_path),
        report=relativize_paths(report),
    )


def _run_score_random_forest(
    request: ScoreRandomForestRequest,
) -> ScoreRandomForestResponse:
    dataset_dir = Path(request.dataset_dir or training_dataset_dir())
    model_dir = Path(request.model_dir or random_forest_model_dir())
    output_dir = Path(request.output_dir or model_dir)
    result = score_random_forest(
        ScoreConfig(
            model_dir=model_dir,
            dataset_dir=dataset_dir,
            output_dir=output_dir,
            split=request.split,
        ),
    )
    return ScoreRandomForestResponse(
        output_dir=relative_path(result.output_dir),
        scores_path=relative_path(result.scores_path),
        red_zones_path=relative_path(result.red_zones_path),
        total_rows=result.total_rows,
        high_risk_rows=result.high_risk_rows,
        high_risk_by_pilot=result.high_risk_by_pilot,
    )


@router.get("/jobs", response_model=MlJobListResponse)
async def list_ml_jobs(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> MlJobListResponse:
    return MlJobListResponse(jobs=list(_ML_JOBS))


@router.post("/datasets/build")
async def build_dataset(
    request: BuildDatasetRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> BuildDatasetResponse | JobEnqueueResponse:
    pilot_cases = _scoped_pilot_cases(_user, request.pilot_cases)
    if sync:
        return await _run_in_thread(_run_build_dataset, request, pilot_cases=pilot_cases)
    return await _enqueue_ml(
        "build-dataset",
        request.model_dump(mode="json"),
        pilot_cases=pilot_cases,
    )


@router.get("/datasets/status", response_model=ArtifactStatusResponse)
async def dataset_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> ArtifactStatusResponse:
    return _artifact_status(training_dataset_dir() / "dataset_manifest.json")


@router.post("/models/lstm/train")
async def train_lstm_model(
    request: TrainLstmRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> TrainLstmResponse | JobEnqueueResponse:
    if sync:
        return await _run_in_thread(_run_train_lstm, request)
    return await _enqueue_ml("train-lstm", request.model_dump(mode="json"))


@router.post("/models/lstm/tune")
async def tune_lstm_model(
    request: LstmTuneRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> TuneLstmResponse | JobEnqueueResponse:
    if sync:
        return await _run_in_thread(_run_tune_lstm, request)
    return await _enqueue_ml("tune-lstm", request.model_dump(mode="json"))


@router.post("/models/lstm/evaluate")
async def evaluate_lstm_model(
    request: LstmPathsRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> EvaluateLstmResponse | JobEnqueueResponse:
    if sync:
        return await _run_in_thread(_run_evaluate_lstm, request)
    return await _enqueue_ml("evaluate-lstm", request.model_dump(mode="json"))


@router.post("/models/lstm/backtest")
async def backtest_lstm_model(
    request: LstmPathsRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> BacktestLstmResponse | JobEnqueueResponse:
    if sync:
        return await _run_in_thread(_run_backtest_lstm, request)
    return await _enqueue_ml("backtest-lstm", request.model_dump(mode="json"))


@router.get("/models/lstm/status", response_model=ArtifactStatusResponse)
async def lstm_model_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> ArtifactStatusResponse:
    manifest_path = lstm_model_dir() / "prediction_manifest.json"
    if not manifest_path.exists():
        training_meta = lstm_model_dir() / "training_meta.json"
        if training_meta.exists():
            manifest_path = training_meta
    return _artifact_status(manifest_path)


@router.post("/models/random-forest/train")
async def train_random_forest_model(
    request: TrainRandomForestRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> TrainRandomForestResponse | JobEnqueueResponse:
    if sync:
        return await _run_in_thread(_run_train_random_forest, request)
    return await _enqueue_ml("train-random-forest", request.model_dump(mode="json"))


@router.post("/models/random-forest/evaluate")
async def evaluate_random_forest_model(
    request: RandomForestPathsRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> EvaluateRandomForestResponse | JobEnqueueResponse:
    if sync:
        return await _run_in_thread(_run_evaluate_random_forest, request)
    return await _enqueue_ml("evaluate-random-forest", request.model_dump(mode="json"))


@router.post("/models/random-forest/score")
async def score_random_forest_model(
    request: ScoreRandomForestRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> ScoreRandomForestResponse | JobEnqueueResponse:
    if sync:
        return await _run_in_thread(_run_score_random_forest, request)
    return await _enqueue_ml("score-random-forest", request.model_dump(mode="json"))


@router.get("/models/random-forest/status", response_model=ArtifactStatusResponse)
async def random_forest_model_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> ArtifactStatusResponse:
    return _artifact_status(random_forest_model_dir() / "metrics.json")


def _run_cluster_vulens(request: ClusterVulensRequest) -> ClusterVulensResponse:
    from ml.vulens.client import VulensUnavailable
    from ml.vulens.records import VulensInputError
    from ml.vulens.run import run_vulens_clustering

    try:
        result = run_vulens_clustering(
            pilot_cases=tuple(request.pilot_cases),
            epochs=request.epochs,
        )
    except VulensInputError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except VulensUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    result["output_path"] = relative_path(result["output_path"])
    return ClusterVulensResponse.model_validate(result)


@router.post("/models/vulens/cluster")
async def cluster_vulens_model(
    request: ClusterVulensRequest,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> ClusterVulensResponse | JobEnqueueResponse:
    if sync:
        return await _run_in_thread(_run_cluster_vulens, request)
    return await _enqueue_ml("cluster-vulens", request.model_dump(mode="json"))


@router.get("/models/vulens/clusters")
async def read_vulens_clusters(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    from ml.vulens.paths import clusters_path

    path = clusters_path()
    if not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No VuLens clusters yet",
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _ml_run_to_response(
    run,
    *,
    metrics: dict[str, float] | None = None,
) -> MlRunResponse:
    return MlRunResponse(
        id=run.id,
        experiment_name=run.experiment_name,
        run_name=run.run_name,
        status=run.status.value,
        parent_run_id=run.parent_run_id,
        created_at=run.created_at,
        ended_at=run.ended_at,
        tags=run.tags,
        params=run.params,
        metrics=metrics or {},
        artifact_dir=relative_path(run.artifact_dir) if run.artifact_dir else None,
    )


def _version_to_response(record) -> ModelVersionResponse:
    return ModelVersionResponse(
        model_name=record.model_name,
        version=record.version,
        run_id=record.run_id,
        stage=record.stage.value,
        artifact_dir=relative_path(record.artifact_dir),
        metrics_summary=record.metrics_summary,
        manifest=record.manifest,
        created_at=record.created_at,
        promoted_at=record.promoted_at,
        promoted_by=record.promoted_by,
    )


@router.get("/ops/runs", response_model=MlRunListResponse)
async def list_ml_runs(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    experiment: str | None = None,
    limit: int = 100,
) -> MlRunListResponse:
    runs = list_runs(experiment, limit=limit)
    return MlRunListResponse(
        runs=[
            _ml_run_to_response(
                run,
                metrics=summarize_run_metrics(run.id),
            )
            for run in runs
        ],
    )


@router.get("/ops/runs/{run_id}", response_model=MlRunDetailResponse)
async def get_ml_run(
    run_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> MlRunDetailResponse:
    run = get_run(run_id)
    if run is None:
        raise ml_http_exception(FileNotFoundError(f"MLOps run not found: {run_id}"))
    metrics = summarize_run_metrics(run_id)
    history_raw = run_metric_history(run_id)
    payload = _ml_run_to_response(run, metrics=metrics)
    return MlRunDetailResponse(
        **payload.model_dump(),
        metric_history={
            key: [{"step": p["step"], "value": p["value"]} for p in points]
            for key, points in history_raw.items()
        },
    )


@router.get("/ops/models/{model_name}/versions", response_model=ModelVersionListResponse)
async def list_model_registry_versions(
    model_name: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = 100,
) -> ModelVersionListResponse:
    versions = list_model_versions(model_name, limit=limit)
    return ModelVersionListResponse(
        model_name=model_name,
        versions=[_version_to_response(record) for record in versions],
    )


@router.post(
    "/ops/models/{model_name}/versions/{version}/promote",
    response_model=PromoteModelResponse,
)
async def promote_model_registry_version(
    model_name: str,
    version: int,
    request: PromoteModelRequest,
    user: Annotated[User, Depends(RequireAdmin)],
) -> PromoteModelResponse:
    def _promote() -> PromoteModelResponse:
        result = promote_model_version(
            model_name,
            version,
            ModelStage(request.stage),
            promoted_by=user.username or user.sub,
            skip_gates=request.skip_gates,
        )
        return PromoteModelResponse(
            model_name=result.model_name,
            version=result.version,
            stage=result.stage.value,
            artifact_dir=relative_path(result.artifact_dir),
            canonical_dir=(
                relative_path(result.canonical_dir) if result.canonical_dir else None
            ),
        )

    return await _run_in_thread(_promote)


def _inference_config_from_request(
    request: InferenceRunRequest,
    *,
    pilot_cases: tuple[str, ...],
) -> InferenceConfig:
    return InferenceConfig(
        mode=request.mode,  # type: ignore[arg-type]
        publish=request.publish,
        check_alerts=request.check_alerts,
        pilot_cases=pilot_cases,
        lstm_model_dir=Path(request.lstm_model_dir or lstm_model_dir()),
        rf_model_dir=Path(request.rf_model_dir or random_forest_model_dir()),
        dataset_dir=Path(request.dataset_dir or training_dataset_dir()),
    )


def _pipeline_to_response(result) -> InferenceRunResponse:
    run = result.run
    entities_published = 0
    if result.forecast_publish:
        entities_published += result.forecast_publish.entities_published
    if result.risk_publish:
        entities_published += result.risk_publish.entities_published
    return InferenceRunResponse(
        run_id=run.run_id,
        mode=run.mode,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        model_versions=run.model_versions,
        metrics=run.metrics,
        errors=run.errors,
        warnings=result.warnings,
        forecast_points=len(result.forecast.forecasts) if result.forecast else 0,
        risk_scores=len(result.risk.scores) if result.risk else 0,
        entities_published=entities_published,
        alerts_triggered=result.alerts.alerts_published if result.alerts else 0,
    )


def _pipeline_to_detail_response(result) -> InferenceRunDetailResponse:
    base = _pipeline_to_response(result)
    return InferenceRunDetailResponse(
        **base.model_dump(),
        forecast_publish_errors=(
            result.forecast_publish.errors if result.forecast_publish else []
        ),
        risk_publish_errors=result.risk_publish.errors if result.risk_publish else [],
        alert_errors=result.alerts.errors if result.alerts else [],
    )


def _inference_run_to_response(run) -> InferenceRunResponse:
    return InferenceRunResponse(
        run_id=run.run_id,
        mode=run.mode,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        model_versions=run.model_versions,
        metrics=run.metrics,
        errors=run.errors,
        forecast_points=int(run.metrics.get("forecast_points", 0)),
        risk_scores=int(run.metrics.get("risk_scores", 0)),
        entities_published=int(
            run.metrics.get("forecast_entities_published", 0)
            + run.metrics.get("risk_entities_published", 0),
        ),
        alerts_triggered=int(run.metrics.get("alerts_triggered", 0)),
    )


def _run_inference(
    request: InferenceRunRequest,
    *,
    pilot_cases: tuple[str, ...],
) -> InferenceRunResponse:
    config = _inference_config_from_request(request, pilot_cases=pilot_cases)
    result = run_inference_pipeline(config)
    return _pipeline_to_response(result)


@router.post("/inference/run")
async def run_inference(
    request: InferenceRunRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> InferenceRunResponse | JobEnqueueResponse:
    request = InferenceRunRequest(**{**request.model_dump(), "mode": "full"})
    pilot_cases = _scoped_pilot_cases(_user, request.pilot_cases)
    if sync:
        return await _run_in_thread(_run_inference, request, pilot_cases=pilot_cases)
    return await _enqueue_ml(
        "inference-run",
        request.model_dump(mode="json"),
        pilot_cases=pilot_cases,
    )


@router.post("/inference/forecast")
async def run_inference_forecast(
    request: InferenceRunRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> InferenceRunResponse | JobEnqueueResponse:
    request = InferenceRunRequest(**{**request.model_dump(), "mode": "lstm"})
    pilot_cases = _scoped_pilot_cases(_user, request.pilot_cases)
    if sync:
        return await _run_in_thread(_run_inference, request, pilot_cases=pilot_cases)
    return await _enqueue_ml(
        "inference-forecast",
        request.model_dump(mode="json"),
        pilot_cases=pilot_cases,
    )


@router.post("/inference/score")
async def run_inference_score(
    request: InferenceRunRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> InferenceRunResponse | JobEnqueueResponse:
    request = InferenceRunRequest(**{**request.model_dump(), "mode": "rf"})
    pilot_cases = _scoped_pilot_cases(_user, request.pilot_cases)
    if sync:
        return await _run_in_thread(_run_inference, request, pilot_cases=pilot_cases)
    return await _enqueue_ml(
        "inference-score",
        request.model_dump(mode="json"),
        pilot_cases=pilot_cases,
    )


@router.get("/inference/runs", response_model=InferenceRunListResponse)
async def list_inference_run_history(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = 20,
) -> InferenceRunListResponse:
    runs = await _run_in_thread(list_inference_runs, limit=limit)
    return InferenceRunListResponse(runs=[_inference_run_to_response(run) for run in runs])


@router.get("/inference/runs/{run_id}", response_model=InferenceRunDetailResponse)
async def get_inference_run_detail(
    run_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> InferenceRunDetailResponse:
    run = await _run_in_thread(get_inference_run, run_id)
    if run is None:
        raise ml_http_exception(FileNotFoundError(f"Inference run not found: {run_id}"))
    return InferenceRunDetailResponse(**_inference_run_to_response(run).model_dump())


@router.get("/inference/status", response_model=InferenceStatusResponse)
async def get_inference_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> InferenceStatusResponse:
    status = await _run_in_thread(inference_status)
    return InferenceStatusResponse(**status)
