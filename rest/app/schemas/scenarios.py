"""Pydantic schemas for what-if scenario API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class InterventionRequest(BaseModel):
    type: str
    pilot_cases: list[str] | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class ScenarioDefinitionRequest(BaseModel):
    name: str
    description: str = ""
    interventions: list[InterventionRequest] = Field(default_factory=list)


class ScenarioRunRequest(BaseModel):
    scenario: ScenarioDefinitionRequest
    pilot_cases: list[str] = Field(default_factory=lambda: ["nestos", "sandanski"])
    forecast_horizons_hours: list[int] = Field(default_factory=lambda: [48, 72])
    lstm_model_dir: str | None = None
    rf_model_dir: str | None = None
    dataset_dir: str | None = None
    history_days: int = 90


class ImpactSummaryResponse(BaseModel):
    pilot_case: str
    horizon_hours: int
    baseline_pm25: float
    scenario_pm25: float
    delta_pm25: float
    delta_pm25_pct: float | None = None
    baseline_no2: float
    scenario_no2: float
    delta_no2: float
    delta_no2_pct: float | None = None
    baseline_risk_level: str | None = None
    scenario_risk_level: str | None = None
    risk_level_change: str | None = None
    trend: str


class ScenarioRunResponse(BaseModel):
    run_id: str
    scenario_name: str
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    model_versions: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    impacts: list[ImpactSummaryResponse] = Field(default_factory=list)
    baseline_metrics: dict[str, Any] = Field(default_factory=dict)
    scenario_metrics: dict[str, Any] = Field(default_factory=dict)


class ScenarioRunDetailResponse(ScenarioRunResponse):
    scenario_definition: dict[str, Any] = Field(default_factory=dict)


class ScenarioRunListResponse(BaseModel):
    runs: list[ScenarioRunResponse]


class InterventionTypeResponse(BaseModel):
    type: str
    label: str
    description: str
    params: dict[str, Any]
    target_columns: list[str]


class InterventionTypeListResponse(BaseModel):
    interventions: list[InterventionTypeResponse]


class ScenarioCompareRequest(BaseModel):
    baseline_run_id: str
    scenario_run_ids: list[str]


class ScenarioComparisonEntryResponse(BaseModel):
    run_id: str
    scenario_name: str
    status: str
    avg_delta_pm25: float | None = None
    avg_delta_no2: float | None = None
    improved_count: int
    worsened_count: int
    impacts: list[ImpactSummaryResponse] = Field(default_factory=list)


class ScenarioCompareResponse(BaseModel):
    baseline_run_id: str
    baseline_scenario_name: str
    entries: list[ScenarioComparisonEntryResponse]
    ranked_by_pm25_improvement: list[str]
