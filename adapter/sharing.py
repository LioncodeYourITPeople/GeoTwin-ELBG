from __future__ import annotations

from typing import Any, Callable


def mount_sharing(add: Callable[..., None], sharing: Any) -> None:
    add("GET", "sharing.requests", sharing, "list_requests")
    add("POST", "sharing.requests_create", sharing, "create_request", json_body=True)
    add("POST", "sharing.requests_decide", sharing, "decide_request", json_body=True)
    add("GET", "sharing.grants", sharing, "list_grants")
    add("POST", "sharing.grants_revoke", sharing, "revoke_grant", json_body=True)
    add("GET", "sharing.audit", sharing, "audit")
