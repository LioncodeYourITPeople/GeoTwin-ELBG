"""Health checks for hosted platform services (not upstream data APIs)."""

from __future__ import annotations

from db.session import AsyncSessionLocal
from sharing.edc.bridge import ping_management
from sharing.edc.settings import get_edc_settings
from sharing.workflow import count_active_grants

DependencyStatus = str  # "ok" | "unavailable" | "not_configured"


async def check_platform_dependencies() -> dict[str, str | dict[str, object]]:
    grants_active = 0
    try:
        async with AsyncSessionLocal() as session:
            grants_active = await count_active_grants(session)
    except Exception:
        grants_active = 0

    settings = get_edc_settings()
    if settings.enabled:
        config_err = settings.configuration_error()
        if config_err:
            return {
                "dataspace": {
                    "mode": "edc",
                    "grants_active": grants_active,
                    "status": "misconfigured",
                    "detail": config_err,
                    "missing": settings.missing_for_runtime(),
                },
            }
        edc_ok = await ping_management()
        return {
            "dataspace": {
                "mode": "edc",
                "grants_active": grants_active,
                "status": "ok" if edc_ok else "degraded",
                "participant_id": settings.participant_id,
                "management_configured": bool(settings.management_url),
            },
        }

    return {
        "dataspace": {
            "mode": "internal",
            "grants_active": grants_active,
            "status": "ok",
        },
    }