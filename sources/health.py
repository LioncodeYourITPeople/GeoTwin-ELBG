"""Health and configuration status for external data sources."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from sources.cams.service import cams_is_configured, ping_cams
from sources.config import (
    get_cams_settings,
    get_copernicus_settings,
    get_eea_settings,
    get_eurostat_settings,
    get_openeo_settings,
    get_osm_settings,
)
from sources.copernicus.service import copernicus_is_configured, ping_copernicus
from sources.eea.service import eea_is_configured, ping_eea
from sources.eurostat.service import eurostat_is_configured, ping_eurostat
from sources.exceptions import SourceError
from sources.models import SourceHealth
from sources.openeo.service import openeo_is_configured, ping_openeo
from sources.osm.service import osm_is_configured, ping_osm
from sources.registry import external_api_sources

PingFn = Callable[[], Awaitable[None]]
IsConfiguredFn = Callable[[], bool]

# Keep platform /health responsive — never wait on a single upstream for long.
DEFAULT_HEALTH_PING_TIMEOUT_S = 2.0

_EXTERNAL_API_CHECKS: dict[str, tuple[IsConfiguredFn, PingFn | None]] = {
    "cams": (cams_is_configured, ping_cams),
    "eea": (eea_is_configured, ping_eea),
    "eurostat": (eurostat_is_configured, ping_eurostat),
    "osm": (osm_is_configured, ping_osm),
    "copernicus-dataspace": (copernicus_is_configured, ping_copernicus),
    "openeo": (openeo_is_configured, ping_openeo),
}


def configured_sources() -> dict[str, bool]:
    return {source_id: check[0]() for source_id, check in _EXTERNAL_API_CHECKS.items()}


async def check_source(
    source_id: str,
    *,
    probe: bool = True,
    ping_timeout: float = DEFAULT_HEALTH_PING_TIMEOUT_S,
) -> SourceHealth:
    check = _EXTERNAL_API_CHECKS.get(source_id)
    if check is None:
        return SourceHealth(
            source_id=source_id,
            configured=False,
            detail="Unknown external data source",
        )

    is_configured, ping_fn = check
    configured = is_configured()
    if not configured:
        return SourceHealth(
            source_id=source_id,
            configured=False,
            detail="Missing credentials or base URL",
        )
    if not probe or ping_fn is None:
        return SourceHealth(
            source_id=source_id,
            configured=True,
            reachable=None,
            detail=None if ping_fn is None else "Reachability not probed",
        )

    try:
        await asyncio.wait_for(ping_fn(), timeout=ping_timeout)
    except TimeoutError:
        return SourceHealth(
            source_id=source_id,
            configured=True,
            reachable=False,
            detail=f"Timed out after {ping_timeout:.0f}s",
        )
    except SourceError as exc:
        return SourceHealth(
            source_id=source_id,
            configured=True,
            reachable=False,
            detail=str(exc),
        )
    except Exception as exc:  # noqa: BLE001 - surface connectivity issues to operators
        return SourceHealth(
            source_id=source_id,
            configured=True,
            reachable=False,
            detail=str(exc),
        )

    return SourceHealth(source_id=source_id, configured=True, reachable=True)


async def check_all_sources(
    *,
    probe: bool = True,
    ping_timeout: float = DEFAULT_HEALTH_PING_TIMEOUT_S,
) -> list[SourceHealth]:
    refs = external_api_sources()
    return list(
        await asyncio.gather(
            *(
                check_source(ref.id, probe=probe, ping_timeout=ping_timeout)
                for ref in refs
            ),
        ),
    )


async def check_all_sources_report(
    *,
    probe: bool = True,
    ping_timeout: float = DEFAULT_HEALTH_PING_TIMEOUT_S,
) -> list[dict[str, object]]:
    """External data source health rows enriched with registry metadata."""
    from sources.registry import get_reference

    reports: list[dict[str, object]] = []
    for health in await check_all_sources(probe=probe, ping_timeout=ping_timeout):
        report: dict[str, object] = health.model_dump()
        ref = get_reference(health.source_id)
        if ref is not None:
            report["name"] = ref.name
            report["url"] = ref.url
            report["description"] = ref.description
        reports.append(report)
    return reports


def clear_settings_cache() -> None:
    get_cams_settings.cache_clear()
    get_eea_settings.cache_clear()
    get_eurostat_settings.cache_clear()
    get_osm_settings.cache_clear()
    get_copernicus_settings.cache_clear()
    get_openeo_settings.cache_clear()
