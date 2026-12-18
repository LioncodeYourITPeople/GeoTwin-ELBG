"""Operator preflight checks (Postgres, Scorpio, Garage, CAMS)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from broker.service import ping_broker
from db.session import ping_database
from files.service import ping_garage
from sources.cams import cams_is_configured, ping_cams
from sharing.edc.bridge import ping_management
from sharing.edc.settings import get_edc_settings
from sources.data_modeller.client import DataModellerClient
from sources.data_modeller.config import data_modeller_is_configured
from sources.exceptions import SourceNotConfiguredError

PreflightStatus = Literal["ok", "failed", "not_configured"]
PING_TIMEOUT_S = 5.0


@dataclass(frozen=True, slots=True)
class PreflightCheck:
    id: str
    label: str
    status: PreflightStatus
    detail: str | None = None


async def _run_check(
    check_id: str,
    label: str,
    *,
    configured: bool = True,
    ping_coro,
) -> PreflightCheck:
    if not configured:
        return PreflightCheck(
            id=check_id,
            label=label,
            status="not_configured",
            detail="Missing credentials or service URL",
        )
    try:
        await asyncio.wait_for(ping_coro, timeout=PING_TIMEOUT_S)
    except TimeoutError:
        return PreflightCheck(
            id=check_id,
            label=label,
            status="failed",
            detail=f"Timed out after {PING_TIMEOUT_S:.0f}s",
        )
    except Exception as exc:  # noqa: BLE001
        return PreflightCheck(
            id=check_id,
            label=label,
            status="failed",
            detail=str(exc),
        )
    return PreflightCheck(id=check_id, label=label, status="ok")


async def _check_edc_management() -> PreflightCheck:
    settings = get_edc_settings()
    if not settings.enabled:
        return PreflightCheck(
            id="edc_management",
            label="EDC management API",
            status="not_configured",
            detail="EDC bridge is disabled (EDC_ENABLED=false)",
        )
    config_err = settings.configuration_error()
    if config_err:
        return PreflightCheck(
            id="edc_management",
            label="EDC management API",
            status="failed",
            detail=config_err,
        )
    async def _ping_edc() -> bool:
        ok = await ping_management()
        if not ok:
            raise RuntimeError("EDC management API unreachable")
        return ok

    return await _run_check(
        "edc_management",
        "EDC management API",
        configured=bool(settings.management_url),
        ping_coro=_ping_edc(),
    )


async def _check_data_modeller() -> PreflightCheck:
    if not data_modeller_is_configured():
        return PreflightCheck(
            id="data_modeller",
            label="EU LDT Data Modeller",
            status="not_configured",
            detail="Set DM_API_URL and DM_SEED_USERNAME / DM_SEED_PASSWORD",
        )

    async def _ping_dm() -> bool:
        try:
            client = DataModellerClient()
        except SourceNotConfiguredError as exc:
            raise RuntimeError(str(exc)) from exc
        ok = await client.ping_live()
        if not ok:
            raise RuntimeError("Data Modeller API health check failed")
        return ok

    return await _run_check(
        "data_modeller",
        "EU LDT Data Modeller",
        configured=True,
        ping_coro=_ping_dm(),
    )


async def _check_cams() -> PreflightCheck:
    configured = cams_is_configured()
    if not configured:
        return PreflightCheck(
            id="cams",
            label="CAMS ADS",
            status="not_configured",
            detail="Set CAMS_API_KEY (ADS personal access token)",
        )
    return await _run_check("cams", "CAMS ADS", configured=True, ping_coro=ping_cams())


async def build_preflight_report() -> dict[str, object]:
    checks = await asyncio.gather(
        _run_check("postgres", "Postgres", ping_coro=ping_database()),
        _run_check("scorpio", "Scorpio NGSI-LD", ping_coro=ping_broker()),
        _run_check("garage", "Garage storage", ping_coro=ping_garage()),
        _check_edc_management(),
        _check_data_modeller(),
        _check_cams(),
    )
    return {
        "checked_at": datetime.now(UTC).isoformat(),
        "checks": [
            {
                "id": check.id,
                "label": check.label,
                "status": check.status,
                "detail": check.detail,
            }
            for check in checks
        ],
    }