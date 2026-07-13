"""Orchestrate what-if scenario simulation pipelines."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from ml.inference.errors import InferenceError
from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK
from ml.ops.registry import resolve_model_version_label
from ml.ops.tracking import start_run
from ml.whatif.config import WhatIfConfig
from ml.whatif.impacts import aggregate_metrics, compute_impacts, impacts_to_dicts
from ml.whatif.runs import ScenarioRun, persist_scenario_run
from ml.whatif.simulate import SimulationResult, run_simulation

logger = logging.getLogger(__name__)

EXPERIMENT_WHATIF = "whatif"


@dataclass
class ScenarioPipelineResult:
    run: ScenarioRun
    simulation: SimulationResult | None = None
    impacts: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _resolve_status(result: ScenarioPipelineResult) -> str:
    if result.run.errors and result.impacts:
        return "partial"
    if result.impacts:
        if result.warnings:
            return "partial"
        return "success"
    if result.run.errors:
        return "failed"
    return "failed"


def _append_unique(messages: list[str], items: list[str]) -> None:
    for item in items:
        if item and item not in messages:
            messages.append(item)


def _collect_forecast_diagnostics(result: ScenarioPipelineResult) -> None:
    simulation = result.simulation
    if simulation is None:
        return

    for forecast in (simulation.baseline_forecast, simulation.scenario_forecast):
        _append_unique(result.warnings, forecast.warnings)
        for pilot_case, message in forecast.pilot_errors.items():
            _append_unique(result.warnings, [f"{pilot_case}: {message}"])

    if result.impacts:
        return

    if not simulation.baseline_forecast.forecasts and not simulation.scenario_forecast.forecasts:
        _append_unique(
            result.warnings,
            ["LSTM forecasts unavailable; showing current risk-score impacts only."],
        )
        if not result.impacts:
            _append_unique(
                result.run.errors,
                [
                    "No LSTM forecast points and no risk scores were produced. "
                    "Build the training dataset (`make ml.dataset`) and train models (`make ml.train`).",
                ],
            )


def _model_versions(simulation: SimulationResult) -> dict[str, str]:
    versions: dict[str, str] = {
        "lstm": resolve_model_version_label(
            MODEL_LSTM_FORECAST,
            simulation.baseline_forecast.model_version,
        ),
    }
    metrics_path = simulation.baseline_risk.model_dir / "metrics.json"
    if metrics_path.exists():
        manifest_version = json.loads(
            metrics_path.read_text(encoding="utf-8"),
        ).get("model_version", "unknown")
        versions["random_forest"] = resolve_model_version_label(
            MODEL_RANDOM_FOREST_RISK,
            manifest_version,
        )
    return versions


def run_scenario_pipeline(
    config: WhatIfConfig,
    *,
    existing_run: ScenarioRun | None = None,
) -> ScenarioPipelineResult:
    """Execute a what-if scenario: baseline vs perturbed model inference."""
    if not config.scenario.name:
        raise ValueError("scenario name is required")

    if existing_run is not None:
        run = existing_run
    else:
        run = ScenarioRun.start(config.scenario.name, config.scenario.to_dict())
        persist_scenario_run(run)

    result = ScenarioPipelineResult(run=run)

    logger.info(
        "Starting scenario run_id=%s name=%s",
        run.run_id,
        config.scenario.name,
    )

    try:
        with start_run(EXPERIMENT_WHATIF, run_name=run.run_id) as tracking:
            tracking.log_param("scenario_name", config.scenario.name)
            tracking.log_param(
                "interventions",
                json.dumps([item.to_dict() for item in config.scenario.interventions]),
            )

            simulation = run_simulation(config)
            result.simulation = simulation
            result.warnings.extend(simulation.warnings)

            impacts = compute_impacts(
                simulation,
                forecast_horizons_hours=config.forecast_horizons_hours,
            )
            result.impacts = impacts_to_dicts(impacts)
            run.impacts = result.impacts

            baseline_metrics, scenario_metrics = aggregate_metrics(
                simulation.baseline_forecast,
                simulation.scenario_forecast,
                simulation.baseline_risk,
                simulation.scenario_risk,
            )
            baseline_metrics["perturbation"] = simulation.perturbation
            run.baseline_metrics = baseline_metrics
            run.scenario_metrics = scenario_metrics
            run.model_versions = _model_versions(simulation)

            run.metrics["impact_count"] = len(result.impacts)
            run.metrics["forecast_points"] = len(simulation.scenario_forecast.forecasts)
            run.metrics["risk_scores"] = len(simulation.scenario_risk.scores)

            tracking.log_metrics(
                {
                    key: float(value)
                    for key, value in run.metrics.items()
                    if isinstance(value, (int, float))
                },
            )

            _collect_forecast_diagnostics(result)
            run.warnings = list(result.warnings)

    except Exception as exc:
        logger.exception("Scenario pipeline failed: %s", exc)
        run.errors.append(str(exc))
        if not isinstance(exc, InferenceError):
            run.errors.append(type(exc).__name__)

    status = _resolve_status(result)
    run.finish(status)
    persist_scenario_run(run)
    from ml.governance.proposals import create_proposal_from_scenario_run_sync

    create_proposal_from_scenario_run_sync(run)
    logger.info(
        "Scenario run_id=%s finished status=%s duration_ms=%s",
        run.run_id,
        run.status,
        run.metrics.get("duration_ms"),
    )
    return result
