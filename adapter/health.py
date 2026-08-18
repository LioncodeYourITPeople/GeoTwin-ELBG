from __future__ import annotations

from typing import Any, Callable


def mount_health(add: Callable[..., None], health: Any) -> None:
    add("GET", "health", health, "check", public=True)
