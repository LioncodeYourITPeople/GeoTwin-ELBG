"""Persist and load generic job result payloads keyed by Procrastinate job id."""

from __future__ import annotations

import json
import traceback
from typing import Any

from geotwin_paths import job_results_dir, relativize_paths


def save_job_result(job_id: int, payload: dict[str, Any]) -> None:
    """Write ``payload`` to ``.geotwin/job-results/{job_id}.json``."""
    path = job_results_dir() / f"{job_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def save_job_error(
    job_id: int,
    exc: BaseException,
    *,
    extra: dict[str, Any] | None = None,
) -> None:
    """Persist a failure payload so the API/UI can show the error message."""
    payload: dict[str, Any] = {
        "ok": False,
        "error": str(exc) or exc.__class__.__name__,
        "error_type": type(exc).__name__,
        "traceback": traceback.format_exc(),
    }
    if extra:
        payload.update(extra)
    save_job_result(job_id, payload)


def load_job_result(job_id: int) -> dict[str, Any] | None:
    """Return the stored result for ``job_id``, or ``None`` if missing."""
    path = job_results_dir() / f"{job_id}.json"
    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    return relativize_paths(payload)


def delete_job_result(job_id: int) -> None:
    path = job_results_dir() / f"{job_id}.json"
    if path.is_file():
        path.unlink()
