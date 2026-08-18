from __future__ import annotations

from typing import Any, Callable


def mount_auth(add: Callable[..., None], auth: Any) -> None:
    add("POST", "auth.login", auth, "login", public=True, json_body=True)
    add(
        "POST",
        "auth.refresh",
        auth,
        "refresh",
        public=True,
        json_body=True,
        optional=True,
    )
