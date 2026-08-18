from __future__ import annotations

from typing import Any, Callable


def mount_sources(add: Callable[..., None], sources: Any) -> None:
    add("GET", "sources.list", sources, "list")
    add("GET", "sources.registry", sources, "registry")
    add("GET", "sources.health", sources, "health")
