"""Sensitivity studies."""

from __future__ import annotations

from typing import Any

from adapter import TmContext

from app.routers import scenarios as scenarios_mod
from app.schemas.scenarios import SensitivityStudyRequest
from app.tm.deps import body_dict, query_int, require_user
from app.tm_normalize import dump, tm_sensitivity_request_from_body, to_tm_sensitivity_run


class Sensitivity:
    async def run(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        mapped = tm_sensitivity_request_from_body(body_dict(ctx))
        request = SensitivityStudyRequest(**mapped)
        product = await scenarios_mod.run_sensitivity_study_endpoint(
            request=request,
            _user=user,
        )
        return to_tm_sensitivity_run(dump(product))

    async def list_runs(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        limit = query_int(ctx, "limit", 20, ge=1, le=100)
        product = await scenarios_mod.list_sensitivity_study_history(
            _user=user,
            limit=limit,
        )
        raw = dump(product)
        studies = raw.get("studies") or raw.get("items") or []
        items = [
            to_tm_sensitivity_run(dump(s) if not isinstance(s, dict) else s) for s in studies
        ]
        return {"items": items, "total": len(items)}

    async def get_run(self, ctx: TmContext, run_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        product = await scenarios_mod.get_sensitivity_study_endpoint(
            study_id=run_id,
            _user=user,
        )
        return to_tm_sensitivity_run(dump(product))

    async def export(self, ctx: TmContext, run_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        product = await scenarios_mod.get_sensitivity_study_endpoint(
            study_id=run_id,
            _user=user,
        )
        data = dump(product)
        normalized = to_tm_sensitivity_run(data)
        return {
            "runId": normalized.get("runId") or run_id,
            "format": "json",
            "data": normalized,
        }
