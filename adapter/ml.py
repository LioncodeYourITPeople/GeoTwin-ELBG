from __future__ import annotations

from typing import Any, Callable


def mount_ml(add: Callable[..., None], ml: Any) -> None:
    add("GET", "ml.jobs", ml, "list_jobs")
    add("POST", "ml.jobs_run", ml, "run_job", json_body=True)
    add("GET", "ml.jobs_runs", ml, "list_runs")
    add("GET", "ml.jobs_run_status", ml, "get_run")
    add("GET", "ml.inference_status", ml, "inference_status")
    add("POST", "ml.inference_run", ml, "run_inference", json_body=True)
    add("GET", "ml.ops_versions", ml, "model_versions")
    add("POST", "ml.ops_promote", ml, "promote_version", json_body=True)
