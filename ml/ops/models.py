"""Pydantic schemas for the GeoTwin MLOps registry."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class RunStatus(StrEnum):
    RUNNING = "running"
    FINISHED = "finished"
    FAILED = "failed"


class ModelStage(StrEnum):
    NONE = "none"
    STAGING = "staging"
    PRODUCTION = "production"
    ARCHIVED = "archived"


MODEL_LSTM_FORECAST = "lstm-forecast"
MODEL_RANDOM_FOREST_RISK = "random-forest-risk"

EXPERIMENT_LSTM_FORECAST = "lstm-forecast"
EXPERIMENT_RANDOM_FOREST_RISK = "random-forest-risk"

CANONICAL_MODEL_DIRS = {
    MODEL_LSTM_FORECAST: "lstm",
    MODEL_RANDOM_FOREST_RISK: "random_forest",
}


class ExperimentRecord(BaseModel):
    id: int
    name: str
    created_at: datetime


class RunRecord(BaseModel):
    id: str
    experiment_name: str
    run_name: str | None = None
    status: RunStatus
    parent_run_id: str | None = None
    created_at: datetime
    ended_at: datetime | None = None
    tags: dict[str, str] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)
    artifact_dir: str | None = None


class RunMetricRecord(BaseModel):
    run_id: str
    key: str
    value: float
    step: int | None = None


class ModelVersionRecord(BaseModel):
    id: int
    model_name: str
    version: int
    run_id: str
    stage: ModelStage
    artifact_dir: str
    metrics_summary: dict[str, Any] = Field(default_factory=dict)
    manifest: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    promoted_at: datetime | None = None
    promoted_by: str | None = None


class PromotionResult(BaseModel):
    model_name: str
    version: int
    stage: ModelStage
    artifact_dir: str
    canonical_dir: str | None = None
