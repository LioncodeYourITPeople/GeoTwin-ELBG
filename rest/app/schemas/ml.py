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
    status: str = "completed"


class TuneLstmResponse(BaseModel):
    best_val_rmse: float | None
    output_dir: str
    tuning_results: dict[str, Any]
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


class ArtifactStatusResponse(BaseModel):
    path: str
    exists: bool
    data: dict[str, Any] | None = None
