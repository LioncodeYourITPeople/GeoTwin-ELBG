"""What-if scenario simulation routes."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated, Any, Callable, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse, Response

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases, intersect_pilot_cases
from geotwin_paths import (
    lstm_model_dir,
    random_forest_model_dir,
    relativize_paths,
    relative_path,
    training_dataset_dir,
)
from ml.fastapi import ml_http_exception
from ml.sensitivity.orchestrator import run_sensitivity_study, sensitivity_config
from ml.sensitivity.covariates import check_sensitivity_covariate_readiness
from ml.sensitivity.problem import problem_from_specs
from ml.sensitivity.runs import (
    SensitivityStudy,
    get_sensitivity_study,
    list_sensitivity_studies,
    persist_sensitivity_study,
)
from ml.whatif.compare import compare_scenario_runs
from ml.whatif.config import WhatIfConfig
from ml.whatif.interventions import (
    ScenarioDefinition,
    list_intervention_types,
    validate_intervention,
)
from ml.whatif.orchestrator import ScenarioPipelineResult, run_scenario_pipeline
from ml.whatif.readiness import check_scenario_readiness
from ml.whatif.runs import ScenarioRun, delete_scenario_run, get_scenario_run, list_scenario_runs, persist_scenario_run

from app.dependencies.roles import RequireAuthenticated
from app.scenario_export import (
    comparison_to_csv,
    load_run_or_raise,
    run_to_brief_html,
    run_to_csv,
    run_to_json,
)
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
    ScenarioReadinessResponse,
    SensitivityCovariateReadinessResponse,
    LeverCovariateStatusResponse,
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
from tasks.scenarios import execute_scenario_run
from tasks.sensitivity import execute_sensitivity_study

router = APIRouter(prefix="/scenarios", tags=["ml-scenarios"])


def _scoped_pilot_cases(user: User, requested: list[str] | None) -> tuple[str, ...]:
    try:
        return intersect_pilot_cases(requested, allowed_pilot_cases(user))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


async def _run_in_thread(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    try:
        return await asyncio.to_thread(func, *args, **kwargs)
    except Exception as exc:
        raise ml_http_exception(exc) from exc


def _scenario_from_request(request: ScenarioDefinitionRequest) -> ScenarioDefinition:
    interventions = tuple(
        validate_intervention(
            {
                "type": item.type,
                "pilot_cases": item.pilot_cases,
                "params": item.params,
                "geometry": item.geometry,
                "label": item.label,
            },
        )
        for item in request.interventions
    )
    return ScenarioDefinition(
        name=request.name,
        description=request.description,
        interventions=interventions,
    )


def _whatif_config_from_request(
    request: ScenarioRunRequest,
    *,
    pilot_cases: tuple[str, ...],
) -> WhatIfConfig:
    return WhatIfConfig(
        scenario=_scenario_from_request(request.scenario),
        pilot_cases=pilot_cases,
        forecast_horizons_hours=tuple(request.forecast_horizons_hours),
        lstm_model_dir=Path(request.lstm_model_dir or lstm_model_dir()),
        rf_model_dir=Path(request.rf_model_dir or random_forest_model_dir()),
        dataset_dir=Path(request.dataset_dir or training_dataset_dir()),
        history_days=request.history_days,
    )


def _run_to_response(
    run,
    *,
    warnings: list[str] | None = None,
    job_id: int | None = None,
) -> ScenarioRunResponse:
    merged_warnings = list(run.warnings or warnings or [])
    return ScenarioRunResponse(
        run_id=run.run_id,
        scenario_name=run.scenario_name,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        model_versions=run.model_versions,
        metrics=run.metrics,
        errors=run.errors,
        warnings=merged_warnings,
        impacts=run.impacts,
        baseline_metrics=run.baseline_metrics,
        scenario_metrics=run.scenario_metrics,
        job_id=job_id,
    )


def _start_scenario_run(
    request: ScenarioRunRequest,
    *,
    pilot_cases: tuple[str, ...],
) -> tuple[WhatIfConfig, ScenarioRun]:
    config = _whatif_config_from_request(request, pilot_cases=pilot_cases)
    if not config.scenario.name:
        raise ValueError("scenario name is required")
    definition = {
        **config.scenario.to_dict(),
        "pilot_cases": list(pilot_cases),
        "forecast_horizons_hours": list(config.forecast_horizons_hours),
        "lstm_model_dir": str(config.lstm_model_dir),
        "rf_model_dir": str(config.rf_model_dir),
        "dataset_dir": str(config.dataset_dir),
        "history_days": config.history_days,
    }
    run = ScenarioRun.start(config.scenario.name, definition)
    persist_scenario_run(run)
    return config, run


def _execute_scenario_pipeline(config: WhatIfConfig, run: ScenarioRun) -> ScenarioPipelineResult:
    return run_scenario_pipeline(config, existing_run=run)


def _execute_scenario(
    request: ScenarioRunRequest,
    *,
    pilot_cases: tuple[str, ...],
) -> ScenarioRunResponse:
    config, run = _start_scenario_run(request, pilot_cases=pilot_cases)
    result = _execute_scenario_pipeline(config, run)
    return _run_to_response(result.run, warnings=result.warnings)


@router.get("/interventions", response_model=InterventionTypeListResponse)
async def get_intervention_types(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> InterventionTypeListResponse:
    types = list_intervention_types()
    return InterventionTypeListResponse(
        interventions=[InterventionTypeResponse(**item) for item in types],
    )


@router.get("/readiness", response_model=ScenarioReadinessResponse)
async def get_scenario_readiness(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> ScenarioReadinessResponse:
    readiness = await _run_in_thread(check_scenario_readiness)
    return ScenarioReadinessResponse(
        lstm_ready=readiness.lstm_ready,
        random_forest_ready=readiness.random_forest_ready,
        dataset_ready=readiness.dataset_ready,
        lstm_model_dir=relative_path(readiness.lstm_model_dir),
        rf_model_dir=relative_path(readiness.rf_model_dir),
        dataset_dir=relative_path(readiness.dataset_dir),
        dataset_train_rows=readiness.dataset_train_rows,
        lookback_steps=readiness.lookback_steps,
        live_rows_per_pilot=readiness.live_rows_per_pilot,
        dataset_rows_per_pilot=readiness.dataset_rows_per_pilot,
        ready=readiness.ready,
        message=readiness.message,
    )


@router.post("/run", response_model=ScenarioRunResponse)
async def run_scenario(
    request: ScenarioRunRequest,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    sync: bool = Query(
        False,
        description="Block until the simulation finishes (for tests/CLI). Default: start async.",
    ),
) -> ScenarioRunResponse:
    pilot_cases = _scoped_pilot_cases(_user, request.pilot_cases)
    try:
        config, run = await _run_in_thread(
            _start_scenario_run,
            request,
            pilot_cases=pilot_cases,
        )
    except Exception as exc:
        raise ml_http_exception(exc) from exc

    if sync:
        result = await _run_in_thread(_execute_scenario_pipeline, config, run)
        return _run_to_response(result.run, warnings=result.warnings)

    job_id = await execute_scenario_run.defer_async(run_id=run.run_id)
    return _run_to_response(run, job_id=job_id)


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
        scenario_definition=relativize_paths(run.scenario_definition),
    )


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scenario_run_endpoint(
    run_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> Response:
    run = await _run_in_thread(get_scenario_run, run_id)
    if run is None:
        raise ml_http_exception(FileNotFoundError(f"Scenario run not found: {run_id}"))
    definition = run.scenario_definition or {}
    interventions = definition.get("interventions") or []
    mentioned: set[str] = set()
    for item in interventions:
        pilots = item.get("pilot_cases") if isinstance(item, dict) else None
        if pilots:
            mentioned.update(str(p) for p in pilots)
    if mentioned:
        allowed = set(allowed_pilot_cases(_user))
        if not mentioned.issubset(allowed):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Run includes pilot cases outside your scope",
            )
    deleted = await _run_in_thread(delete_scenario_run, run_id)
    if not deleted:
        raise ml_http_exception(FileNotFoundError(f"Scenario run not found: {run_id}"))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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


@router.get("/runs/{run_id}/export")
async def export_scenario_run(
    run_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    format: Literal["csv", "json"] = Query(default="csv"),
) -> Response:
    run = await _run_in_thread(load_run_or_raise, run_id)
    if format == "json":
        content = run_to_json(run)
        media_type = "application/json"
        filename = f"scenario-{run_id}.json"
    else:
        content = run_to_csv(run)
        media_type = "text/csv"
        filename = f"scenario-{run_id}.csv"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/runs/{run_id}/brief", response_class=HTMLResponse)
async def scenario_run_brief(
    run_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> HTMLResponse:
    run = await _run_in_thread(load_run_or_raise, run_id)
    return HTMLResponse(content=run_to_brief_html(run))


@router.post("/compare/export")
async def export_scenario_comparison(
    request: ScenarioCompareRequest,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    format: Literal["csv"] = Query(default="csv"),
) -> Response:
    if format != "csv":
        raise ml_http_exception(ValueError("Only CSV export is supported for comparisons"))
    content = await _run_in_thread(
        comparison_to_csv,
        request.baseline_run_id,
        tuple(request.scenario_run_ids),
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="scenario-comparison.csv"',
        },
    )


def _study_to_response(
    study,
    *,
    warnings: list[str] | None = None,
    job_id: int | None = None,
) -> SensitivityStudyResponse:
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
        job_id=job_id,
    )


def _execute_sensitivity(
    request: SensitivityStudyRequest,
    *,
    pilot_cases: tuple[str, ...],
) -> SensitivityStudyResponse:
    specs = [item.model_dump() for item in request.parameters]
    problem = problem_from_specs(
        specs,
        output_metric=request.output_metric,  # type: ignore[arg-type]
        reference_value=request.reference_percent,
    )
    config = sensitivity_config(
        problem,
        pilot_cases=pilot_cases,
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


@router.get(
    "/sensitivity/readiness",
    response_model=SensitivityCovariateReadinessResponse,
)
async def get_sensitivity_covariate_readiness(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> SensitivityCovariateReadinessResponse:
    readiness = await _run_in_thread(check_sensitivity_covariate_readiness)
    return SensitivityCovariateReadinessResponse(
        levers=[
            LeverCovariateStatusResponse(**lever.to_dict()) for lever in readiness.levers
        ],
        all_ready=readiness.all_ready,
        message=readiness.message,
        dataset_dir=readiness.dataset_dir,
        source=readiness.source,
    )


@router.post("/sensitivity", response_model=SensitivityStudyResponse)
async def run_sensitivity_study_endpoint(
    request: SensitivityStudyRequest,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    sync: bool = Query(
        False,
        description="Block until the study finishes (for tests/CLI). Default: start async.",
    ),
) -> SensitivityStudyResponse:
    pilot_cases = _scoped_pilot_cases(_user, request.pilot_cases)
    if sync:
        return await _run_in_thread(
            _execute_sensitivity,
            request,
            pilot_cases=pilot_cases,
        )

    specs = [item.model_dump() for item in request.parameters]
    problem = problem_from_specs(
        specs,
        output_metric=request.output_metric,  # type: ignore[arg-type]
        reference_value=request.reference_percent,
    )
    study = SensitivityStudy.start(
        name=request.name,
        problem=problem.to_dict(),
        methods=list(request.methods),
    )
    persist_sensitivity_study(study)
    job_id = await execute_sensitivity_study.defer_async(
        study_id=study.study_id,
        payload=request.model_dump(mode="json"),
        pilot_cases=list(pilot_cases),
    )
    return _study_to_response(study, job_id=job_id)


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
    response = _study_to_response(study)
    return SensitivityStudyResponse(**relativize_paths(response.model_dump()))
