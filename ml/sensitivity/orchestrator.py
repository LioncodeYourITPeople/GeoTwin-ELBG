"""Orchestrate sensitivity analysis studies."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Literal

from ml.ops.tracking import start_run
from ml.whatif.config import WhatIfConfig
from ml.whatif.interventions import ScenarioDefinition

from ml.sensitivity.covariates import filter_sensitivity_problem
from ml.sensitivity.evaluator import ScenarioEvaluator
from ml.sensitivity.narrative import SensitivitySummary, build_summary
from ml.sensitivity.oat import OATResult, run_oat
from ml.sensitivity.problem import SensitivityProblem
from ml.sensitivity.quantify import QuantifiedImpact, quantify_from_oat
from ml.sensitivity.rank import FactorRanking, rank_factors
from ml.sensitivity.runs import SensitivityStudy, persist_sensitivity_study
from ml.sensitivity.sobol import run_sobol
from ml.sensitivity.types import SobolResult

logger = logging.getLogger(__name__)

EXPERIMENT_WHATIF = "whatif"
SensitivityMethod = Literal["oat", "sobol"]


@dataclass
class SensitivityStudyResult:
    study: SensitivityStudy
    oat_result: OATResult | None = None
    sobol_result: SobolResult | None = None
    quantified_impacts: list[QuantifiedImpact] = field(default_factory=list)
    rankings: list[FactorRanking] = field(default_factory=list)
    summary: SensitivitySummary | None = None
    warnings: list[str] = field(default_factory=list)


def _resolve_status(result: SensitivityStudyResult) -> str:
    if result.study.errors:
        if result.rankings:
            return "partial"
        return "failed"
    if not result.rankings:
        return "failed"
    return "success"


def run_sensitivity_study(
    config: WhatIfConfig,
    problem: SensitivityProblem,
    *,
    name: str = "Sensitivity study",
    methods: tuple[SensitivityMethod, ...] = ("oat",),
    oat_steps: int = 11,
    sobol_samples: int = 64,
    ranking_method: str = "combined",
    existing_study: SensitivityStudy | None = None,
) -> SensitivityStudyResult:
    """Run OAT and/or Sobol sensitivity analysis and persist results."""
    study = existing_study or SensitivityStudy.start(
        name=name,
        problem=problem.to_dict(),
        methods=list(methods),
    )
    if existing_study is not None:
        study.name = name
        study.problem = problem.to_dict()
        study.methods = list(methods)
        study.status = "running"
        study.finished_at = None
    result = SensitivityStudyResult(study=study)

    logger.info("Starting sensitivity study_id=%s name=%s", study.study_id, name)

    try:
        with start_run(EXPERIMENT_WHATIF, run_name=study.study_id) as tracking:
            tracking.log_param("study_type", "sensitivity")
            tracking.log_param("methods", json.dumps(list(methods)))
            tracking.log_param("output_metric", problem.output_metric)

            evaluator = ScenarioEvaluator(config, problem)
            result.warnings.extend(evaluator.warnings)
            filtered_problem, filter_warnings = filter_sensitivity_problem(
                problem,
                evaluator._baseline_frame,  # noqa: SLF001
            )
            result.warnings.extend(filter_warnings)
            if filtered_problem.parameters != problem.parameters:
                evaluator.set_problem(filtered_problem)
            problem = filtered_problem
            study.problem = problem.to_dict()

            oat_result: OATResult | None = None
            sobol_result: SobolResult | None = None

            if "oat" in methods:
                oat_result = run_oat(evaluator, problem, steps=oat_steps)
                result.oat_result = oat_result
                study.oat_result = oat_result.to_dict()

            if "sobol" in methods and len(problem.parameters) >= 1:
                sobol_result = run_sobol(
                    evaluator,
                    problem,
                    n_samples=sobol_samples,
                )
                result.sobol_result = sobol_result
                study.sobol_result = sobol_result.to_dict()

            if oat_result is None and sobol_result is not None:
                raise ValueError("Sobol-only studies require OAT for quantified impacts")

            if oat_result is not None:
                quantified = quantify_from_oat(oat_result, problem, sobol_result)
                rankings = rank_factors(
                    oat_result,
                    quantified,
                    problem,
                    sobol_result,
                    method=ranking_method,  # type: ignore[arg-type]
                )
                summary = build_summary(
                    rankings,
                    quantified,
                    problem,
                    warnings=tuple(result.warnings),
                )

                result.quantified_impacts = quantified
                result.rankings = rankings
                result.summary = summary

                study.quantified_impacts = [item.to_dict() for item in quantified]
                study.rankings = [item.to_dict() for item in rankings]
                study.summary = summary.to_dict()

            study.metrics["parameter_count"] = len(problem.parameters)
            study.metrics["ranking_count"] = len(result.rankings)
            tracking.log_metrics(
                {
                    key: float(value)
                    for key, value in study.metrics.items()
                    if isinstance(value, (int, float))
                },
            )

    except Exception as exc:
        logger.exception("Sensitivity study failed: %s", exc)
        study.errors.append(str(exc))
        study.errors.append(type(exc).__name__)

    study.warnings.extend(result.warnings)
    status = _resolve_status(result)
    study.finish(status)  # type: ignore[arg-type]
    persist_sensitivity_study(study)
    from ml.governance.proposals import create_proposal_from_sensitivity_study_sync

    create_proposal_from_sensitivity_study_sync(study)
    logger.info(
        "Sensitivity study_id=%s finished status=%s duration_ms=%s",
        study.study_id,
        study.status,
        study.metrics.get("duration_ms"),
    )
    return result


def sensitivity_config(
    problem: SensitivityProblem,
    *,
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski"),
    forecast_horizons_hours: tuple[int, ...] = (48, 72),
    lstm_model_dir: Any = None,
    rf_model_dir: Any = None,
    dataset_dir: Any = None,
    history_days: int = 90,
) -> WhatIfConfig:
    """Build a minimal WhatIfConfig for sensitivity evaluation."""
    from pathlib import Path

    from geotwin_paths import (
        lstm_model_dir as default_lstm_dir,
        random_forest_model_dir as default_rf_dir,
        training_dataset_dir as default_dataset_dir,
    )

    scenario = ScenarioDefinition(
        name="sensitivity-baseline",
        description="Baseline for sensitivity analysis",
        interventions=(),
    )
    return WhatIfConfig(
        scenario=scenario,
        pilot_cases=pilot_cases,
        forecast_horizons_hours=forecast_horizons_hours,
        lstm_model_dir=Path(lstm_model_dir or default_lstm_dir()),
        rf_model_dir=Path(rf_model_dir or default_rf_dir()),
        dataset_dir=Path(dataset_dir or default_dataset_dir()),
        history_days=history_days,
    )
