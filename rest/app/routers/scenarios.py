"""What-if scenario simulation routes."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated, Any, Callable

from fastapi import APIRouter, Depends

from auth.models import User
from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from ml.fastapi import ml_http_exception
from ml.sensitivity.orchestrator import run_sensitivity_study, sensitivity_config
from ml.sensitivity.problem import problem_from_specs
from ml.sensitivity.runs import get_sensitivity_study, list_sensitivity_studies
from ml.whatif.compare import compare_scenario_runs
from ml.whatif.config import WhatIfConfig
from ml.whatif.interventions import Intervention, ScenarioDefinition, list_intervention_types
from ml.whatif.orchestrator import run_scenario_pipeline
from ml.whatif.runs import get_scenario_run, list_scenario_runs

from app.dependencies.roles import RequireAuthenticated
from app.schemas.scenarios import (
    InterventionTypeListResponse,
    InterventionTypeResponse,
    ScenarioCompareRequest,
    ScenarioCompareResponse,
    ScenarioComparisonEntryResponse,
    ScenarioDefinitionRequest,
    ScenarioRunDetailResponse,
    ScenarioRunListResponse,
    ScenarioRunRequest,
    ScenarioRunResponse,
    SensitivityStudyRequest,
    SensitivityStudyResponse,
    SensitivityStudyListResponse,
    SensitivityStudySummaryResponse,
    SensitivitySummaryResponse,
    QuantifiedImpactResponse,
    FactorRankingResponse,
    OATResultResponse,
    OATCurveResponse,
    SobolResultResponse,
)

router = APIRouter(prefix="/ml/scenarios", tags=["ml-scenarios"])


async def _run_in_thread(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    try:
        return await asyncio.to_thread(func, *args, **kwargs)
    except Exception as exc:
        raise ml_http_exception(exc) from exc


def _scenario_from_request(request: ScenarioDefinitionRequest) -> ScenarioDefinition:
    interventions = tuple(
        Intervention(
            type=item.type,
            pilot_cases=tuple(item.pilot_cases) if item.pilot_cases else None,
            params=item.params,
        )
        for item in request.interventions
    )
    return ScenarioDefinition(
        name=request.name,
        description=request.description,
        interventions=interventions,
    )


def _whatif_config_from_request(request: ScenarioRunRequest) -> WhatIfConfig:
    return WhatIfConfig(
        scenario=_scenario_from_request(request.scenario),
        pilot_cases=tuple(request.pilot_cases),
        forecast_horizons_hours=tuple(request.forecast_horizons_hours),
        lstm_model_dir=Path(request.lstm_model_dir or lstm_model_dir()),
        rf_model_dir=Path(request.rf_model_dir or random_forest_model_dir()),
        dataset_dir=Path(request.dataset_dir or training_dataset_dir()),
        history_days=request.history_days,
    )


def _run_to_response(run, *, warnings: list[str] | None = None) -> ScenarioRunResponse:
    return ScenarioRunResponse(
        run_id=run.run_id,
        scenario_name=run.scenario_name,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        model_versions=run.model_versions,
        metrics=run.metrics,
        errors=run.errors,
        warnings=warnings or [],
        impacts=run.impacts,
        baseline_metrics=run.baseline_metrics,
        scenario_metrics=run.scenario_metrics,
    )


def _execute_scenario(request: ScenarioRunRequest) -> ScenarioRunResponse:
    config = _whatif_config_from_request(request)
    result = run_scenario_pipeline(config)
    return _run_to_response(result.run, warnings=result.warnings)


@router.get("/interventions", response_model=InterventionTypeListResponse)
async def get_intervention_types(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> InterventionTypeListResponse:
    types = list_intervention_types()
    return InterventionTypeListResponse(
        interventions=[InterventionTypeResponse(**item) for item in types],
    )


@router.post("/run", response_model=ScenarioRunResponse)
async def run_scenario(
    request: ScenarioRunRequest,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> ScenarioRunResponse:
    return await _run_in_thread(_execute_scenario, request)


@router.get("/runs", response_model=ScenarioRunListResponse)
async def list_scenario_run_history(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = 20,
) -> ScenarioRunListResponse:
    runs = await _run_in_thread(list_scenario_runs, limit=limit)
    return ScenarioRunListResponse(runs=[_run_to_response(run) for run in runs])


@router.get("/runs/{run_id}", response_model=ScenarioRunDetailResponse)
async def get_scenario_run_detail(
    run_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> ScenarioRunDetailResponse:
    run = await _run_in_thread(get_scenario_run, run_id)
    if run is None:
        raise ml_http_exception(FileNotFoundError(f"Scenario run not found: {run_id}"))
    base = _run_to_response(run)
    return ScenarioRunDetailResponse(
        **base.model_dump(),
        scenario_definition=run.scenario_definition,
    )


@router.post("/compare", response_model=ScenarioCompareResponse)
async def compare_scenarios(
    request: ScenarioCompareRequest,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> ScenarioCompareResponse:
    comparison = await _run_in_thread(
        compare_scenario_runs,
        request.baseline_run_id,
        tuple(request.scenario_run_ids),
    )
    return ScenarioCompareResponse(
        baseline_run_id=comparison.baseline_run_id,
        baseline_scenario_name=comparison.baseline_scenario_name,
        entries=[
            ScenarioComparisonEntryResponse(
                run_id=entry.run_id,
                scenario_name=entry.scenario_name,
                status=entry.status,
                avg_delta_pm25=entry.avg_delta_pm25,
                avg_delta_no2=entry.avg_delta_no2,
                improved_count=entry.improved_count,
                worsened_count=entry.worsened_count,
                impacts=entry.impacts,
            )
            for entry in comparison.entries
        ],
        ranked_by_pm25_improvement=comparison.ranked_by_pm25_improvement,
    )


def _study_to_response(study, *, warnings: list[str] | None = None) -> SensitivityStudyResponse:
    if hasattr(study, "study"):
        study_obj = study.study
        extra_warnings = list(getattr(study, "warnings", []) or [])
    else:
        study_obj = study
        extra_warnings = []

    summary = study_obj.summary or {}
    oat = study_obj.oat_result
    sobol = study_obj.sobol_result
    all_warnings = list(study_obj.warnings) + extra_warnings
    if warnings:
        all_warnings.extend(warnings)

    return SensitivityStudyResponse(
        study_id=study_obj.study_id,
        name=study_obj.name,
        status=study_obj.status,
        started_at=study_obj.started_at,
        finished_at=study_obj.finished_at,
        methods=study_obj.methods,
        problem=study_obj.problem,
        metrics=study_obj.metrics,
        errors=study_obj.errors,
        warnings=all_warnings,
        oat_result=OATResultResponse(**oat) if oat else None,
        sobol_result=SobolResultResponse(**sobol) if sobol else None,
        quantified_impacts=[
            QuantifiedImpactResponse(**item) for item in study_obj.quantified_impacts
        ],
        rankings=[FactorRankingResponse(**item) for item in study_obj.rankings],
        summary=SensitivitySummaryResponse(**summary) if summary else None,
    )


def _execute_sensitivity(request: SensitivityStudyRequest) -> SensitivityStudyResponse:
    specs = [item.model_dump() for item in request.parameters]
    problem = problem_from_specs(
        specs,
        output_metric=request.output_metric,  # type: ignore[arg-type]
        reference_value=request.reference_percent,
    )
    config = sensitivity_config(
        problem,
        pilot_cases=tuple(request.pilot_cases),
        forecast_horizons_hours=tuple(request.forecast_horizons_hours),
        lstm_model_dir=Path(request.lstm_model_dir or lstm_model_dir()),
        rf_model_dir=Path(request.rf_model_dir or random_forest_model_dir()),
        dataset_dir=Path(request.dataset_dir or training_dataset_dir()),
        history_days=request.history_days,
    )
    methods = tuple(request.methods)  # type: ignore[arg-type]
    result = run_sensitivity_study(
        config,
        problem,
        name=request.name,
        methods=methods,
        oat_steps=request.oat_steps,
        sobol_samples=request.sobol_samples,
        ranking_method=request.ranking_method,
    )
    return _study_to_response(result)


@router.post("/sensitivity", response_model=SensitivityStudyResponse)
async def run_sensitivity_study_endpoint(
    request: SensitivityStudyRequest,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> SensitivityStudyResponse:
    return await _run_in_thread(_execute_sensitivity, request)


@router.get("/sensitivity/studies", response_model=SensitivityStudyListResponse)
async def list_sensitivity_study_history(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = 20,
) -> SensitivityStudyListResponse:
    studies = await _run_in_thread(list_sensitivity_studies, limit=limit)
    return SensitivityStudyListResponse(
        studies=[
            SensitivityStudySummaryResponse(
                study_id=study.study_id,
                name=study.name,
                status=study.status,
                started_at=study.started_at,
                finished_at=study.finished_at,
                methods=study.methods,
                headline=(study.summary or {}).get("headline"),
            )
            for study in studies
        ],
    )


@router.get("/sensitivity/{study_id}", response_model=SensitivityStudyResponse)
async def get_sensitivity_study_endpoint(
    study_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> SensitivityStudyResponse:
    study = await _run_in_thread(get_sensitivity_study, study_id)
    if study is None:
        raise ml_http_exception(FileNotFoundError(f"Sensitivity study not found: {study_id}"))
    return _study_to_response(study)
