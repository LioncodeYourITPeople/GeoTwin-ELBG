from __future__ import annotations

from typing import Any, Callable


def mount_privacy(add: Callable[..., None], privacy: Any) -> None:
    add("GET", "privacy.me", privacy, "me")
    add("GET", "privacy.export", privacy, "export")
    add("POST", "privacy.erasure", privacy, "erasure_request", json_body=True)
    add("GET", "compliance.ai_notice", privacy, "ai_notice")
    add("GET", "admin.audit_access", privacy, "audit_access")
