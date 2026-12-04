"""Procrastinate tasks for ML batch actions and inference."""

from __future__ import annotations

import logging
from typing import Any

import procrastinate
from procrastinate.exceptions import JobAborted
from pydantic import BaseModel

from tasks.abort import raise_if_aborted
from tasks.results import save_job_error, save_job_result

logger = logging.getLogger(__name__)

ml_bp = procrastinate.Blueprint()

_ML_ACTIONS = frozenset(
    {
        "build-dataset",
        "train-lstm",
        "tune-lstm",
        "evaluate-lstm",
        "backtest-lstm",
        "train-random-forest",
        "evaluate-random-forest",
        "score-random-forest",
        "cluster-vulens",
        "inference-run",
        "inference-forecast",
        "inference-score",
    }
)


def _dump(model: BaseModel | dict[str, Any]) -> dict[str, Any]:
    if isinstance(model, BaseModel):
        return model.model_dump(mode="json")
    return dict(model)


@ml_bp.task(pass_context=True)
def run_ml_action(
    context: procrastinate.JobContext,
    action: str,
    payload: dict[str, Any],
    pilot_cases: list[str] | None = None,
) -> None:
    """Execute a catalogued ML batch action and store the response JSON."""
    from app.schemas.ml import (
        BuildDatasetRequest,
        InferenceRunRequest,
        LstmPathsRequest,
        LstmTuneRequest,
        ClusterVulensRequest,
        RandomForestPathsRequest,
        ScoreRandomForestRequest,
        TrainLstmRequest,
        TrainRandomForestRequest,
    )
    from app.routers.ml import (
        _run_backtest_lstm,
        _run_build_dataset,
        _run_cluster_vulens,
        _run_evaluate_lstm,
        _run_evaluate_random_forest,
        _run_inference,
        _run_score_random_forest,
        _run_train_lstm,
        _run_train_random_forest,
        _run_tune_lstm,
    )

    assert context.job.id is not None
    job_id = context.job.id

    if action not in _ML_ACTIONS:
        exc = ValueError(f"Unknown ML action: {action}")
        save_job_error(job_id, exc, extra={"action": action})
        raise exc

    logger.info("Worker starting ml action=%s job_id=%s", action, job_id)
    pilots = tuple(pilot_cases or ())

    try:
        raise_if_aborted(context)
        if action == "build-dataset":
            result = _run_build_dataset(BuildDatasetRequest(**payload), pilot_cases=pilots)
        elif action == "train-lstm":
            result = _run_train_lstm(TrainLstmRequest(**payload))
        elif action == "tune-lstm":
            result = _run_tune_lstm(LstmTuneRequest(**payload))
        elif action == "evaluate-lstm":
            result = _run_evaluate_lstm(LstmPathsRequest(**payload))
        elif action == "backtest-lstm":
            result = _run_backtest_lstm(LstmPathsRequest(**payload))
        elif action == "train-random-forest":
            result = _run_train_random_forest(TrainRandomForestRequest(**payload))
        elif action == "evaluate-random-forest":
            result = _run_evaluate_random_forest(RandomForestPathsRequest(**payload))
        elif action == "score-random-forest":
            result = _run_score_random_forest(ScoreRandomForestRequest(**payload))
        elif action == "cluster-vulens":
            result = _run_cluster_vulens(ClusterVulensRequest(**payload))
        elif action in {"inference-run", "inference-forecast", "inference-score"}:
            mode = {
                "inference-run": "full",
                "inference-forecast": "lstm",
                "inference-score": "rf",
            }[action]
            request = InferenceRunRequest(**{**payload, "mode": mode})
            result = _run_inference(request, pilot_cases=pilots)
        else:
            raise ValueError(f"Unhandled ML action: {action}")

        raise_if_aborted(context)
        save_job_result(job_id, {"ok": True, "action": action, "result": _dump(result)})
        logger.info("Worker finished ml action=%s job_id=%s", action, job_id)
    except JobAborted:
        logger.info("Worker aborted ml action=%s job_id=%s", action, job_id)
        raise
    except Exception as exc:
        logger.exception("Worker failed ml action=%s job_id=%s", action, job_id)
        save_job_error(job_id, exc, extra={"action": action})
        raise
