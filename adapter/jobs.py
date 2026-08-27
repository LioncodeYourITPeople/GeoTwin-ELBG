from __future__ import annotations

from typing import Any, Callable


def mount_jobs(add: Callable[..., None], jobs: Any) -> None:
    # worker before {job_id} so the literal path is not captured as an id
    add("GET", "jobs.worker", jobs, "worker_status")
    add("GET", "jobs.list", jobs, "list")
    add("GET", "jobs.get", jobs, "get")
    add("GET", "jobs.result", jobs, "result")
    add("POST", "jobs.cancel", jobs, "cancel")
    add("POST", "jobs.retry", jobs, "retry")
