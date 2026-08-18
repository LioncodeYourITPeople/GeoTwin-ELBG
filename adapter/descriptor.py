from __future__ import annotations

from typing import Any, Callable

from adapter.context import TmContext
from adapter.paths import API_VERSION


class _StaticDescriptor:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload

    async def get(self, ctx: TmContext) -> dict[str, Any]:
        return self.payload


def mount_descriptor(add: Callable[..., None], payload: dict[str, Any]) -> None:
    body = {**payload, "apiVersion": payload.get("apiVersion") or API_VERSION}
    handler = _StaticDescriptor(body)
    add("GET", "descriptor", handler, "get", public=True)
