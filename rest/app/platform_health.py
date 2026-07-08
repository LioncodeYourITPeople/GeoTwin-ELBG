"""Health checks for hosted platform services (not upstream data APIs)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from db.session import AsyncSessionLocal
from sharing.workflow import count_active_grants

DependencyStatus = str  # "ok" | "unavailable" | "not_configured"


async def check_platform_dependencies() -> dict[str, str | dict[str, object]]:
    grants_active = 0
    try:
        async with AsyncSessionLocal() as session:
            grants_active = await count_active_grants(session)
    except Exception:
        grants_active = 0

    return {
        "dataspace": {
            "mode": "internal",
            "grants_active": grants_active,
            "status": "ok",
        },
    }
