"""Procrastinate tasks for sensitivity studies."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import procrastinate
from procrastinate.exceptions import JobAborted

from tasks.abort import raise_if_aborted

from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from ml.sensitivity.orchestrator import run_sensitivity_study, sensitivity_config
from ml.sensitivity.problem import problem_from_specs
from ml.sensitivity.runs import get_sensitivity_study, persist_sensitivity_study

logger = logging.getLogger(__name__)

sensitivity_bp = procrastinate.Blueprint()


@sensitivity_bp.task(pass_context=True)
def execute_sensitivity_study(
    context: procrastinate.JobContext,
    study_id: str,
    payload: dict[str, Any],
    pilot_cases: list[str],
) -> None:
    """Execute a sensitivity study that was persisted as status=running."""
    from app.schemas.scenarios import SensitivityStudyRequest

    logger.info("Worker starting sensitivity study_id=%s", study_id)
    raise_if_aborted(context)
    study = get_sensitivity_study(study_id)
    if study is None:
        logger.error("Sensitivity study %s not found — aborting", study_id)
        return
    if study.status != "running":
        logger.warning(
            "Sensitivity study %s already has status=%s — skipping",
            study_id,
            study.status,
        )
        return

    try:
        raise_if_aborted(context)
        request = SensitivityStudyRequest(**payload)
        specs = [item.model_dump() for item in request.parameters]
        problem = problem_from_specs(
            specs,
            output_metric=request.output_metric,  # type: ignore[arg-type]
            reference_value=request.reference_percent,
        )
        config = sensitivity_config(
            problem,
            pilot_cases=tuple(pilot_cases),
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
            existing_study=study,
        )
        raise_if_aborted(context)
        logger.info(
            "Worker finished sensitivity study_id=%s status=%s",
            result.study_id,
            result.status,
        )
    except JobAborted:
        logger.info("Worker aborted sensitivity study_id=%s", study_id)
        raise
    except Exception:
        logger.exception("Worker failed sensitivity study_id=%s", study_id)
        study.status = "failed"
        study.errors.append(f"Worker error — check logs for study_id={study_id}")
        persist_sensitivity_study(study)
