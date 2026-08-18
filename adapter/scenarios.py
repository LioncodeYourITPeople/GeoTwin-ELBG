from __future__ import annotations

from typing import Any, Callable


def mount_scenarios(add: Callable[..., None], scenarios: Any) -> None:
    add("GET", "scenarios.readiness", scenarios, "readiness")
    add("POST", "scenarios.run", scenarios, "run", json_body=True)
    add("GET", "scenarios.runs", scenarios, "list_runs")
    add("POST", "scenarios.compare", scenarios, "compare", json_body=True)
    add("GET", "scenarios.export", scenarios, "export", optional=True)
    add("GET", "scenarios.run_get", scenarios, "get_run")
