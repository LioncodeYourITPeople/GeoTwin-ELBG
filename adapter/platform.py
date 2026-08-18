from __future__ import annotations

from typing import Any, Callable


def mount_platform(add: Callable[..., None], platform: Any) -> None:
    add("GET", "platform.status", platform, "status")
    add("GET", "platform.overview", platform, "overview")
    add("GET", "platform.options", platform, "options")
    add("GET", "platform.data_health", platform, "data_health")
    add("GET", "platform.analytics", platform, "analytics", optional=True)
    add("GET", "platform.reports", platform, "reports", optional=True)
    add(
        "POST",
        "platform.reports_generate",
        platform,
        "generate_report",
        optional=True,
        json_body=True,
    )
