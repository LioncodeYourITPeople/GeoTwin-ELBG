from __future__ import annotations

from typing import Any, Callable


def mount_governance(add: Callable[..., None], governance: Any) -> None:
    add("GET", "proposals.list", governance, "list_proposals")
    add("POST", "proposals.create", governance, "create_proposal", json_body=True)
    add("GET", "proposals.get", governance, "get_proposal")
    add("POST", "proposals.decide", governance, "decide", json_body=True)
    add("GET", "notifications.list", governance, "list_notifications")
