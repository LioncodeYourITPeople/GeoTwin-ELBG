"""Ingestion pipeline list / run / backfill."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from adapter import TmContext

from app.routers import pipelines as pipelines_mod
from app.routers.pipelines import BackfillRequest
from app.tm.deps import body_dict, require_admin
from app.tm_normalize import dump


class TmBackfillBody(BaseModel):
    graph: str | None = None
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
    until: datetime | None = None
    end: datetime | None = None
    sources: list[str] | None = None
    resume: bool = True
    build_dataset: bool = False
    dataset_output: str | None = None

    model_config = {"populate_by_name": True}


class Pipelines:
    async def list(self, ctx: TmContext) -> dict[str, Any]:
        user = require_admin(ctx)
        product = await pipelines_mod.list_pipelines(_user=user)
        return {"items": [dump(g) for g in product.graphs]}

    async def backfill(self, ctx: TmContext) -> dict[str, Any]:
        user = require_admin(ctx)
        body = TmBackfillBody.model_validate(body_dict(ctx))
        until = body.until
        end = body.end
        if body.from_ and until is None:
            until = datetime.fromisoformat(body.from_.replace("Z", "+00:00"))
        if body.to and end is None:
            end = datetime.fromisoformat(body.to.replace("Z", "+00:00"))

        sources = body.sources
        if not sources and body.graph and body.graph != "all":
            sources = ["all"]

        product_body = BackfillRequest(
            until=until,
            end=end,
            sources=sources or ["all"],  # type: ignore[arg-type]
            resume=body.resume,
            build_dataset=body.build_dataset,
            dataset_output=body.dataset_output,
        )
        result = await pipelines_mod.backfill_sources(body=product_body, _user=user)
        raw = dump(result)
        return {
            "accepted": True,
            "graph": body.graph or "all",
            "from": body.from_,
            "to": body.to,
            **raw,
        }

    async def run(self, ctx: TmContext, graph_name: str) -> dict[str, Any]:
        user = require_admin(ctx)
        result = await pipelines_mod.run_pipeline(graph_name=graph_name, _user=user)
        raw = dump(result)
        return {"accepted": True, "graph": graph_name, **raw}
