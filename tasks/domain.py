"""Map Procrastinate tasks to domain run stores for results, cancel, and retry."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from geotwin_paths import relativize_paths
from tasks.results import load_job_result


def resolve_job_result(task_name: str, task_kwargs: dict[str, Any], job_id: int) -> dict[str, Any] | None:
    """Return a domain or generic result payload for a finished job."""
    if task_name.endswith("execute_scenario_run"):
        run_id = task_kwargs.get("run_id")
        if run_id:
            from ml.whatif.runs import get_scenario_run

            run = get_scenario_run(str(run_id))
            if run is not None:
                return relativize_paths(run.to_dict())
        return None

    if task_name.endswith("execute_sensitivity_study"):
        study_id = task_kwargs.get("study_id")
        if study_id:
            from ml.sensitivity.runs import get_sensitivity_study

            study = get_sensitivity_study(str(study_id))
            if study is not None:
                return relativize_paths(study.to_dict())
        return None

    return load_job_result(job_id)


def mark_domain_cancelled(task_name: str, task_kwargs: dict[str, Any]) -> None:
    """Mark linked domain artifacts as cancelled/failed so clients stop polling."""
    if task_name.endswith("execute_scenario_run"):
        run_id = task_kwargs.get("run_id")
        if not run_id:
            return
        from ml.whatif.runs import get_scenario_run, persist_scenario_run

        run = get_scenario_run(str(run_id))
        if run is not None and run.status == "running":
            run.status = "failed"
            run.finished_at = datetime.now(UTC)
            run.errors.append("Cancelled via job queue")
            persist_scenario_run(run)
        return

    if task_name.endswith("execute_sensitivity_study"):
        study_id = task_kwargs.get("study_id")
        if not study_id:
            return
        from ml.sensitivity.runs import get_sensitivity_study, persist_sensitivity_study

        study = get_sensitivity_study(str(study_id))
        if study is not None and study.status == "running":
            study.status = "failed"
            study.finished_at = datetime.now(UTC)
            study.errors.append("Cancelled via job queue")
            persist_sensitivity_study(study)


def mark_domain_retry(task_name: str, task_kwargs: dict[str, Any]) -> None:
    """Reset linked domain artifacts to running before a Procrastinate retry."""
    if task_name.endswith("execute_scenario_run"):
        run_id = task_kwargs.get("run_id")
        if not run_id:
            return
        from ml.whatif.runs import get_scenario_run, persist_scenario_run

        run = get_scenario_run(str(run_id))
        if run is not None:
            run.status = "running"
            run.finished_at = None
            run.errors = [e for e in run.errors if e != "Cancelled via job queue"]
            persist_scenario_run(run)
        return

    if task_name.endswith("execute_sensitivity_study"):
        study_id = task_kwargs.get("study_id")
        if not study_id:
            return
        from ml.sensitivity.runs import get_sensitivity_study, persist_sensitivity_study

        study = get_sensitivity_study(str(study_id))
        if study is not None:
            study.status = "running"
            study.finished_at = None
            study.errors = [e for e in study.errors if e != "Cancelled via job queue"]
            persist_sensitivity_study(study)
