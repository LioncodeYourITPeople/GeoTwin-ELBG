"""Procrastinate task blueprint for what-if scenario runs."""

from __future__ import annotations

import logging
from pathlib import Path

import procrastinate
from procrastinate.exceptions import JobAborted

from tasks.abort import raise_if_aborted

from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from ml.whatif.config import WhatIfConfig
from ml.whatif.interventions import ScenarioDefinition, validate_intervention
from ml.whatif.orchestrator import run_scenario_pipeline
from ml.whatif.runs import ScenarioRun, get_scenario_run, persist_scenario_run

logger = logging.getLogger(__name__)

scenarios_bp = procrastinate.Blueprint()


def _reconstruct_config(scenario_definition: dict) -> WhatIfConfig:
    """Rebuild a :class:`WhatIfConfig` from the full request payload stored by the API."""
    interventions = tuple(
        validate_intervention(
            {
                "type": item["type"],
                "pilot_cases": item.get("pilot_cases"),
                "params": item.get("params") or {},
                "geometry": item.get("geometry"),
                "label": item.get("label"),
            },
        )
        for item in scenario_definition.get("interventions") or []
    )
    scenario = ScenarioDefinition(
        name=scenario_definition.get("name", ""),
        description=scenario_definition.get("description", ""),
        interventions=interventions,
    )
    return WhatIfConfig(
        scenario=scenario,
        pilot_cases=tuple(scenario_definition.get("pilot_cases") or []),
        forecast_horizons_hours=tuple(scenario_definition.get("forecast_horizons_hours") or (48, 72)),
        lstm_model_dir=Path(scenario_definition.get("lstm_model_dir") or lstm_model_dir()),
        rf_model_dir=Path(scenario_definition.get("rf_model_dir") or random_forest_model_dir()),
        dataset_dir=Path(scenario_definition.get("dataset_dir") or training_dataset_dir()),
        history_days=scenario_definition.get("history_days", 90),
    )


@scenarios_bp.task(pass_context=True)
def execute_scenario_run(context: procrastinate.JobContext, run_id: str) -> None:
    """Execute a what-if scenario run by its persisted run_id.

    The run must already exist in ``ml_scenario_runs`` with status ``running``.
    This task loads the persisted definition, reconstructs the config, and calls
    :func:`run_scenario_pipeline`.
    """
    logger.info("Worker starting scenario run_id=%s", run_id)
    raise_if_aborted(context)

    run: ScenarioRun | None = get_scenario_run(run_id)
    if run is None:
        logger.error("Scenario run %s not found — aborting", run_id)
        return

    if run.status != "running":
        logger.warning("Scenario run %s already has status=%s — skipping", run_id, run.status)
        return

    try:
        raise_if_aborted(context)
        config = _reconstruct_config(run.scenario_definition)
        run_scenario_pipeline(config, existing_run=run)
        raise_if_aborted(context)
        logger.info("Worker finished scenario run_id=%s", run_id)
    except JobAborted:
        logger.info("Worker aborted scenario run_id=%s", run_id)
        raise
    except Exception:
        logger.exception("Worker failed scenario run_id=%s", run_id)
        run.status = "failed"
        run.errors.append(f"Worker error — check logs for run_id={run_id}")
        persist_scenario_run(run)
