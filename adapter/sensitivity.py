from __future__ import annotations

from typing import Any, Callable


def mount_sensitivity(add: Callable[..., None], sensitivity: Any) -> None:
    add("POST", "sensitivity.run", sensitivity, "run", json_body=True)
    add("GET", "sensitivity.runs", sensitivity, "list_runs")
    add("GET", "sensitivity.export", sensitivity, "export", optional=True)
    add("GET", "sensitivity.run_get", sensitivity, "get_run")
