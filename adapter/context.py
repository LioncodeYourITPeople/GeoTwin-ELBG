"""Request context passed to framework-agnostic handlers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass
class TmContext:
    """Per-request data. ``user`` is None on public routes."""

    user: Any | None
    query: Mapping[str, str]
    body: Any | None = None
    raw_body: bytes | None = None
    path_params: dict[str, str] = field(default_factory=dict)

    def query_bool(self, key: str, default: bool = False) -> bool:
        raw = self.query.get(key)
        if raw is None:
            return default
        return raw.lower() in {"1", "true", "yes", "on"}


def has_method(obj: Any, name: str) -> bool:
    """True when ``obj.name`` is an implemented coroutine/callable."""
    fn = getattr(obj, name, None)
    if fn is None or not callable(fn):
        return False
    if getattr(fn, "__isabstractmethod__", False):
        return False
    return True
