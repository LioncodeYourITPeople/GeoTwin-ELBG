"""Public Twin Manager health probe."""

from __future__ import annotations

import asyncio
from typing import Any

from adapter import TmContext
from broker.service import broker_is_configured, ping_broker
from catalog.map_layers import load_map_registry
from db.session import ping_database
from files.config import get_garage_settings
from files.service import garage_is_configured, ping_garage
from sources.health import DEFAULT_HEALTH_PING_TIMEOUT_S, check_all_sources_report

from app.platform_health import check_platform_dependencies
from app.routers.catalog import check_catalog_health


class Health:
    async def check(self, ctx: TmContext) -> dict[str, Any]:
        sources = ctx.query_bool("sources")

        async def _database() -> str:
            try:
                await ping_database()
                return "ok"
            except Exception:
                return "unavailable"

        async def _garage() -> str:
            if not garage_is_configured():
                return "not_configured"
            try:
                await ping_garage()
                return "ok"
            except Exception:
                return "unavailable"

        async def _scorpio() -> str:
            if not broker_is_configured():
                return "not_configured"
            try:
                await ping_broker()
                return "ok"
            except Exception:
                return "unavailable"

        async def _catalog() -> str:
            try:
                check_catalog_health()
                return "ok"
            except Exception:
                return "unavailable"

        async def _map_layers() -> str:
            try:
                load_map_registry()
                return "ok"
            except Exception:
                return "unavailable"

        database, garage, scorpio, catalog, map_layers, platforms, source_rows = (
            await asyncio.gather(
                _database(),
                _garage(),
                _scorpio(),
                _catalog(),
                _map_layers(),
                check_platform_dependencies(),
                check_all_sources_report(
                    probe=sources,
                    ping_timeout=DEFAULT_HEALTH_PING_TIMEOUT_S,
                ),
            )
        )

        checks = {
            "postgres": database,
            "broker": scorpio,
            "objectStore": garage,
            "catalog": catalog,
            "mapLayers": map_layers,
        }
        critical = (database, catalog)
        soft = (scorpio, garage, map_layers)
        if any(value == "unavailable" for value in critical):
            overall = "error"
        elif any(value == "unavailable" for value in soft):
            overall = "degraded"
        else:
            overall = "ok"

        garage_public_endpoint: str | None = None
        if garage_is_configured():
            garage_public_endpoint = get_garage_settings().garage_s3_public_endpoint

        return {
            "status": overall,
            "checks": checks,
            "database": database,
            "garage": garage,
            "garage_s3_public_endpoint": garage_public_endpoint,
            "scorpio": scorpio,
            "catalog": catalog,
            "map_layers": map_layers,
            "dataspace": platforms["dataspace"],
            "sources": source_rows,
            "sources_probed": sources,
        }
