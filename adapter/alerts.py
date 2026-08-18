from __future__ import annotations

from typing import Any, Callable


def mount_alerts(add: Callable[..., None], alerts: Any) -> None:
    add("GET", "alerts.active", alerts, "active")
    add("GET", "alerts.get", alerts, "get")
    add("POST", "alerts.acknowledge", alerts, "acknowledge", json_body=True)
    add("POST", "alerts.dismiss", alerts, "dismiss", json_body=True)
    add(
        "POST",
        "alerts.proposals",
        alerts,
        "create_proposal",
        optional=True,
        json_body=True,
    )
