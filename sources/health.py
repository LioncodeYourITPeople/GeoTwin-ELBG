"""Health and configuration status for external data sources."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from sources.cams.service import cams_is_configured, ping_cams
from sources.ckan.service import ckan_is_configured, ping_ckan
from sources.config import (
    get_cams_settings,
    get_ckan_settings,
    get_copernicus_settings,
    get_edc_settings,
    get_eea_settings,
    get_eurostat_settings,
    get_openeo_settings,
    get_osm_settings,
)
from sources.copernicus.service import copernicus_is_configured, ping_copernicus
from sources.edc.service import edc_is_configured, ping_edc
from sources.eea.service import eea_is_configured, ping_eea
from sources.eurostat.service import eurostat_is_configured, ping_eurostat
from sources.exceptions import SourceError
from sources.models import SourceHealth
from sources.openeo.service import openeo_is_configured, ping_openeo
from sources.osm.service import osm_is_configured, ping_osm
from sources.registry import external_api_sources

PingFn = Callable[[], Awaitable[None]]
IsConfiguredFn = Callable[[], bool]

_SOURCE_CHECKS: dict[str, tuple[IsConfiguredFn, PingFn | None]] = {
    "cams": (cams_is_configured, ping_cams),
    "eea": (eea_is_configured, ping_eea),
    "eurostat": (eurostat_is_configured, ping_eurostat),
    "osm": (osm_is_configured, ping_osm),
    "copernicus-dataspace": (copernicus_is_configured, ping_copernicus),
    "openeo": (openeo_is_configured, ping_openeo),
    "ckan": (ckan_is_configured, ping_ckan),
    "edc": (edc_is_configured, ping_edc),
}


def configured_sources() -> dict[str, bool]:
    return {source_id: check[0]() for source_id, check in _SOURCE_CHECKS.items()}


async def check_source(source_id: str) -> SourceHealth:
    check = _SOURCE_CHECKS.get(source_id)
    if check is None:
        return SourceHealth(
            source_id=source_id,
            configured=False,
            detail="Unknown external API source",
        )

    is_configured, ping_fn = check
    configured = is_configured()
    if not configured:
        return SourceHealth(
            source_id=source_id,
            configured=False,
            detail="Missing credentials or base URL",
        )
    if ping_fn is None:
        return SourceHealth(source_id=source_id, configured=True)

    try:
        await ping_fn()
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


async def check_all_sources() -> list[SourceHealth]:
    return [await check_source(ref.id) for ref in external_api_sources()]


def clear_settings_cache() -> None:
    get_cams_settings.cache_clear()
    get_eea_settings.cache_clear()
    get_eurostat_settings.cache_clear()
    get_osm_settings.cache_clear()
    get_copernicus_settings.cache_clear()
    get_openeo_settings.cache_clear()
    get_ckan_settings.cache_clear()
    get_edc_settings.cache_clear()
