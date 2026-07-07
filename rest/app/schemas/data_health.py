"""Pydantic schemas for platform data health."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DataHealthActionResponse(BaseModel):
    id: str
    label: str
    description: str
    kind: Literal["cli", "api", "link"]
    command: str | None = None
    href: str | None = None
    api_method: str | None = None
    api_path: str | None = None
    min_role: str | None = None


class DataHealthCheckResponse(BaseModel):
    id: str
    category: Literal["ingestion", "dataset", "models", "inference"]
    label: str
    status: Literal["ok", "warning", "critical", "unknown"]
    detail: str | None = None
    current: str | None = None
    required: str | None = None
    actions: list[DataHealthActionResponse] = Field(default_factory=list)


class PilotDataCoverageResponse(BaseModel):
    pilot_case: str
    historized_aq_observations: int
    live_inference_rows: int
    dataset_rows: int
    lstm_lookback_ready: bool


class DataHealthResponse(BaseModel):
    overall: Literal["healthy", "degraded", "unhealthy"]
    checked_at: datetime
    pilot_cases: list[str]
    lookback_steps: int
    checks: list[DataHealthCheckResponse]
    pilots: list[PilotDataCoverageResponse]
    scenario_ready: bool
    summary: str
    live_inference_checked: bool
