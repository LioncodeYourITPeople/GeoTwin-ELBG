"""Pydantic schemas for what-if scenario API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class InterventionRequest(BaseModel):
    type: str
    pilot_cases: list[str] | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    geometry: dict[str, Any] | None = None
    label: str | None = None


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
    baseline_pm10: float = 0.0
    scenario_pm10: float = 0.0
    delta_pm10: float = 0.0
    delta_pm10_pct: float | None = None
    baseline_o3: float = 0.0
    scenario_o3: float = 0.0
    delta_o3: float = 0.0
    delta_o3_pct: float | None = None
    baseline_risk_level: str | None = None
    scenario_risk_level: str | None = None
    risk_level_change: str | None = None
    trend: str
    longitude: float | None = None
    latitude: float | None = None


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
    job_id: int | None = None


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
    requires_geometry: bool = False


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


class ScenarioReadinessResponse(BaseModel):
    lstm_ready: bool
    random_forest_ready: bool
    dataset_ready: bool
    lstm_model_dir: str
    rf_model_dir: str
    dataset_dir: str
    dataset_train_rows: int | None = None
    lookback_steps: int = 24
    live_rows_per_pilot: dict[str, int] = Field(default_factory=dict)
    dataset_rows_per_pilot: dict[str, int] = Field(default_factory=dict)
    ready: bool
    message: str | None = None


class LeverCovariateStatusResponse(BaseModel):
    lever_id: str
    label: str
    ready: bool
    columns_present: list[str] = Field(default_factory=list)
    columns_missing: list[str] = Field(default_factory=list)
    remediation: str


class SensitivityCovariateReadinessResponse(BaseModel):
    levers: list[LeverCovariateStatusResponse]
    all_ready: bool
    message: str | None = None
    dataset_dir: str
    source: str


class SensitivityParameterSpec(BaseModel):
    intervention_type: str
    param_key: str
    bounds: list[float] | None = None


class SensitivityStudyRequest(BaseModel):
    name: str = "Sensitivity study"
    parameters: list[SensitivityParameterSpec] = Field(default_factory=list)
    methods: list[str] = Field(default_factory=lambda: ["oat"])
    oat_steps: int = 11
    sobol_samples: int = 64
    reference_percent: float = 20.0
    output_metric: str = "delta_pm25_pct"
    ranking_method: str = "combined"
    pilot_cases: list[str] = Field(default_factory=lambda: ["nestos", "sandanski"])
    forecast_horizons_hours: list[int] = Field(default_factory=lambda: [48, 72])
    lstm_model_dir: str | None = None
    rf_model_dir: str | None = None
    dataset_dir: str | None = None
    history_days: int = 90


class ImpactIntervalResponse(BaseModel):
    metric: str
    point: float
    lower: float
    upper: float
    level: float = 0.95
    n_samples: int | None = None
    method: str = "percentile"


class QuantifiedImpactResponse(BaseModel):
    parameter: str
    label: str
    at_value: float
    unit: str
    absolute_delta_pm25: float
    absolute_delta_no2: float
    relative_delta_pm25_pct: float | None = None
    relative_delta_no2_pct: float | None = None
    absolute_delta_pm10: float = 0.0
    absolute_delta_o3: float = 0.0
    relative_delta_pm10_pct: float | None = None
    relative_delta_o3_pct: float | None = None
    elasticity: float | None = None
    importance_share_pct: float | None = None
    impact_intervals: list[ImpactIntervalResponse] = Field(default_factory=list)


class FactorRankingResponse(BaseModel):
    rank: int
    factor_id: str
    label: str
    impact_pm25_pct: float | None = None
    impact_pm25_abs: float
    direction: str
    confidence: str
    score: float
    importance_share_pct: float | None = None
    impact_intervals: list[ImpactIntervalResponse] = Field(default_factory=list)


class OATCurveResponse(BaseModel):
    parameter: str
    label: str
    values: list[float]
    outputs: list[float]
    impact_outputs: list[dict[str, Any]]


class OATResultResponse(BaseModel):
    output_metric: str
    curves: list[OATCurveResponse]


class SobolResultResponse(BaseModel):
    parameters: list[str]
    labels: list[str]
    first_order: dict[str, float]
    total_order: dict[str, float]
    first_order_conf: dict[str, float]
    total_order_conf: dict[str, float]
    n_samples: int


class SensitivitySummaryResponse(BaseModel):
    headline: str
    bullets: list[str]
    caveat: str
    locale: str


class SensitivityStudyResponse(BaseModel):
    study_id: str
    name: str
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    methods: list[str] = Field(default_factory=list)
    problem: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    oat_result: OATResultResponse | None = None
    sobol_result: SobolResultResponse | None = None
    quantified_impacts: list[QuantifiedImpactResponse] = Field(default_factory=list)
    rankings: list[FactorRankingResponse] = Field(default_factory=list)
    summary: SensitivitySummaryResponse | None = None
    job_id: int | None = None


class SensitivityStudySummaryResponse(BaseModel):
    study_id: str
    name: str
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    methods: list[str] = Field(default_factory=list)
    headline: str | None = None


class SensitivityStudyListResponse(BaseModel):
    studies: list[SensitivityStudySummaryResponse]
