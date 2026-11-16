"""Root /health when Twin Manager management routes are disabled."""

from __future__ import annotations

from fastapi import APIRouter, Request

from adapter.context import TmContext
from adapter.http import invoke
from app.tm.health import Health

router = APIRouter(tags=["health"])
_health = Health()


@router.get("/health")
async def platform_health(request: Request) -> dict:
    ctx = TmContext(user=None, query=dict(request.query_params))
    return await invoke(_health.check, ctx)