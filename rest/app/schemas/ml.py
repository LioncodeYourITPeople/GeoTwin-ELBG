"""Pydantic models for ML API routes."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MlJobInfo(BaseModel):
    id: str
    name: str
    description: str
    method: str
    path: str


class MlJobListResponse(BaseModel):
    jobs: list[MlJobInfo]


class BuildDatasetRequest(BaseModel):
    start: datetime | None = None
    end: datetime | None = None
    freq: str = "6h"
    pilot_cases: list[str] = Field(default_factory=lambda: ["nestos", "sandanski"])
    drop_rows_without_weather: bool = False
    strict_quality: bool = False
    cache_dir: str = ".cache/ml"
    output_dir: str | None = None


class BuildDatasetResponse(BaseModel):
    train_rows: int
    val_rows: int
    test_rows: int
    output_dir: str
    manifest_path: str
    warnings: list[str] = Field(default_factory=list)
    status: str = "completed"


class LstmConfigRequest(BaseModel):
    lookback_steps: int = 24
    forecast_steps: int = 12
    encoder_layers: int = 2
    decoder_layers: int = 2
    hidden_units: int = 128
    learning_rate: float = 1e-3
    batch_size: int = 32
    max_epochs: int = 100
    patience: int = 10
    seed: int = 42


class LstmPathsRequest(BaseModel):
    dataset_dir: str | None = None
    model_dir: str | None = None
    output_dir: str | None = None


class TrainLstmRequest(LstmConfigRequest, LstmPathsRequest):
    pass


class LstmTuneRequest(LstmConfigRequest, LstmPathsRequest):
    tune_epochs: int = 50
    tune_patience: int = 8


class TrainLstmResponse(BaseModel):
    epochs_run: int
    best_val_rmse: float
    best_checkpoint: str
    output_dir: str
    warnings: list[str] = Field(default_factory=list)
    run_id: str | None = None
    model_version: int | None = None
    status: str = "completed"


class TuneLstmResponse(BaseModel):
    best_val_rmse: float | None
    output_dir: str
    tuning_results: dict[str, Any]
    run_id: str | None = None
    model_version: int | None = None
    status: str = "completed"


class EvaluateLstmResponse(BaseModel):
    report_path: str
    report: dict[str, Any]
    status: str = "completed"


class BacktestLstmResponse(BaseModel):
    report_path: str
    report: dict[str, Any]
    status: str = "completed"


class TrainRandomForestRequest(BaseModel):
    dataset_dir: str | None = None
    output_dir: str | None = None
    n_estimators: int = 200
    max_depth: int | None = 12
    random_state: int = 42


class TrainRandomForestResponse(BaseModel):
    output_dir: str
    model_path: str
    metrics_path: str
    train_accuracy: float | None
    val_accuracy: float | None
    val_metrics: dict[str, Any]
    feature_importance: dict[str, float]
    run_id: str | None = None
    model_version: int | None = None
    status: str = "completed"


class RandomForestPathsRequest(BaseModel):
    dataset_dir: str | None = None
    model_dir: str | None = None
    output_dir: str | None = None


class EvaluateRandomForestResponse(BaseModel):
    report_path: str
    report: dict[str, Any]
    status: str = "completed"


class ScoreRandomForestRequest(RandomForestPathsRequest):
    split: str = "test"


class ScoreRandomForestResponse(BaseModel):
    output_dir: str
    scores_path: str
    red_zones_path: str
    total_rows: int
    high_risk_rows: int
    high_risk_by_pilot: dict[str, int]
    status: str = "completed"


class ClusterVulensRequest(BaseModel):
    epochs: int = 200
    pilot_cases: list[str] = Field(default_factory=lambda: ["nestos", "sandanski"])


class VulensClusterSummary(BaseModel):
    cluster_label: float | int | str
    higher: list[str] = Field(default_factory=list)
    lower: list[str] = Field(default_factory=list)


class ClusterVulensResponse(BaseModel):
    output_path: str
    n_cells: int
    n_clusters: int
    clusters: list[VulensClusterSummary]
    missing_sources: list[str]
    status: str = "completed"


class ArtifactStatusResponse(BaseModel):
    path: str
    exists: bool
    data: dict[str, Any] | None = None


class MlRunResponse(BaseModel):
    id: str
    experiment_name: str
    run_name: str | None = None
    status: str
    parent_run_id: str | None = None
    created_at: datetime
    ended_at: datetime | None = None
    tags: dict[str, str] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, float] = Field(default_factory=dict)
    artifact_dir: str | None = None


class MlRunListResponse(BaseModel):
    runs: list[MlRunResponse]


class MetricHistoryPoint(BaseModel):
    step: int | None = None
    value: float


class MlRunDetailResponse(MlRunResponse):
    metric_history: dict[str, list[MetricHistoryPoint]] = Field(default_factory=dict)


class ModelVersionResponse(BaseModel):
    model_name: str
    version: int
    run_id: str
    stage: str
    artifact_dir: str
    metrics_summary: dict[str, Any] = Field(default_factory=dict)
    manifest: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    promoted_at: datetime | None = None
    promoted_by: str | None = None


class ModelVersionListResponse(BaseModel):
    model_name: str
    versions: list[ModelVersionResponse]


class PromoteModelRequest(BaseModel):
    stage: str = "production"
    skip_gates: bool = False


class PromoteModelResponse(BaseModel):
    model_name: str
    version: int
    stage: str
    artifact_dir: str
    canonical_dir: str | None = None
    status: str = "completed"


class InferenceRunRequest(BaseModel):
    mode: str = "full"
    publish: bool = False
    check_alerts: bool = True
    pilot_cases: list[str] = Field(default_factory=lambda: ["nestos", "sandanski"])
    lstm_model_dir: str | None = None
    rf_model_dir: str | None = None
    dataset_dir: str | None = None


class InferenceRunResponse(BaseModel):
    run_id: str
    mode: str
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    model_versions: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    forecast_points: int = 0
    risk_scores: int = 0
    entities_published: int = 0
    alerts_triggered: int = 0


class InferenceRunDetailResponse(InferenceRunResponse):
    forecast_publish_errors: list[str] = Field(default_factory=list)
    risk_publish_errors: list[str] = Field(default_factory=list)
    alert_errors: list[str] = Field(default_factory=list)


class InferenceRunListResponse(BaseModel):
    runs: list[InferenceRunResponse]


class InferenceStatusResponse(BaseModel):
    lstm_model_available: bool
    rf_model_available: bool
    lstm_model_dir: str
    rf_model_dir: str
    latest_run: dict[str, Any] | None = None
    next_ml_forecast: str | None = None
    next_ml_score: str | None = None
