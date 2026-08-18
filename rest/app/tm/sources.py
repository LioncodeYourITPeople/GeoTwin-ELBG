"""External data sources."""

from __future__ import annotations

from typing import Any

from adapter import TmContext, TwinError
from sources.health import check_source
from sources.registry import get_reference

from app.routers import sources as sources_mod
from app.tm.deps import require_user
from app.tm_normalize import dump, iso_now


class Sources:
    async def list(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        product = await sources_mod.list_sources(_user=user)
        items = []
        for src in product.sources:
            raw = dump(src)
            items.append(
                {
                    "id": raw["id"],
                    "name": raw["name"],
                    "kind": "http",
                    "enabled": bool(raw.get("configured", True)),
                    **raw,
                }
            )
        return {"items": items}

    async def registry(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        refs = await sources_mod.list_source_registry(_user=user)
        return {"items": [dump(ref) for ref in refs]}

    async def health(self, ctx: TmContext, source_id: str) -> dict[str, Any]:
        require_user(ctx)
        ref = get_reference(source_id)
        if ref is None:
            raise TwinError(404, "not_found", f"Unknown source: {source_id}")
        health = await check_source(source_id)
        if not health.configured:
            src_status = "error"
        elif health.reachable is False:
            src_status = "degraded"
        else:
            src_status = "ok"
        return {
            "id": source_id,
            "status": src_status,
            "checkedAt": iso_now(),
            "detail": health.detail,
            "configured": health.configured,
            "reachable": health.reachable,
            "name": ref.name,
        }
