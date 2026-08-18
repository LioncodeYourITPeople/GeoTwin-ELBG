from __future__ import annotations

from typing import Any, Callable


def mount_pipelines(add: Callable[..., None], pipelines: Any) -> None:
    add("GET", "pipelines.list", pipelines, "list")
    add("POST", "pipelines.backfill", pipelines, "backfill", json_body=True)
    add("GET", "pipelines.run_status", pipelines, "run_status", optional=True)
    add("POST", "pipelines.run", pipelines, "run", json_body=True)
