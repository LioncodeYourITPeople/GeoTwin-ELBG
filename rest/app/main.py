from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import asyncio
import json
from typing import Any

from fastapi import FastAPI, Query, Response
from fastapi.responses import HTMLResponse

from fastapi.middleware.cors import CORSMiddleware

from db.session import ping_database
from broker.service import broker_is_configured, ping_broker
from files.service import garage_is_configured, ping_garage
from sources.health import DEFAULT_HEALTH_PING_TIMEOUT_S, check_all_sources_report
from catalog.map_layers import load_map_registry

from app.core.config import get_settings
from app.infra_portal import render_infra_portal_html
from app.middleware.access_audit import AccessAuditMiddleware
from app.middleware.access_log import AccessLogMiddleware
from app.platform_health import check_platform_dependencies
from app.routers.admin_audit import router as admin_audit_router
from app.routers.alerts import router as alerts_router
from app.routers.auth import router as auth_router
from app.routers.broker import router as broker_router
from app.routers.compliance import router as compliance_router
from app.routers.files import router as files_router
from app.routers.layers import router as layers_router
from app.routers.me import router as me_router
from app.routers.ngsi_ld import router as ngsi_ld_router
from app.routers.ml import router as ml_router
from app.routers.scenarios import router as scenarios_router
from app.routers.pipelines import router as pipelines_router
from app.routers.sources import router as sources_router
from app.routers.catalog import catalog_jsonld, check_catalog_health, router as catalog_router
from app.routers.open_data import router as open_data_router
from app.routers.map import router as map_router
from app.routers.platform import router as platform_router
from app.routers.privacy import router as privacy_router
from app.routers.proposals import router as proposals_router
from app.routers.sharing import router as sharing_router
from app.routers.tm import router as tm_router
from app.routers.twin import router as twin_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    yield


settings = get_settings()

app = FastAPI(
    title="GeoTwin API",
    description="Local Digital Twin backend API",
    version=settings.api_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(AccessLogMiddleware)
app.add_middleware(AccessAuditMiddleware)

app.include_router(twin_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(tm_router, prefix="/api/tm")
app.include_router(me_router, prefix="/api", tags=["user"])
app.include_router(privacy_router, prefix="/api")
app.include_router(compliance_router, prefix="/api")
app.include_router(admin_audit_router, prefix="/api")
app.include_router(alerts_router, prefix="/api")
app.include_router(ngsi_ld_router, prefix="/api")
app.include_router(broker_router, prefix="/api")
app.include_router(files_router, prefix="/api")
app.include_router(pipelines_router, prefix="/api")
app.include_router(ml_router, prefix="/api")
app.include_router(scenarios_router, prefix="/api/ml")
app.include_router(sources_router, prefix="/api")
app.include_router(layers_router, prefix="/api")
app.include_router(catalog_router, prefix="/api")
app.include_router(open_data_router, prefix="/api")
app.include_router(map_router, prefix="/api")
app.include_router(platform_router, prefix="/api")
app.include_router(proposals_router, prefix="/api")
app.include_router(sharing_router, prefix="/api")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def infra_portal() -> str:
    return render_infra_portal_html()


@app.get("/catalog.jsonld")
async def catalog_jsonld_export() -> dict[str, Any]:
    return catalog_jsonld()


@app.get("/catalog.rdf")
async def catalog_rdf_export() -> Response:
    return Response(
        content=json.dumps(catalog_jsonld(), indent=2),
        media_type="application/ld+json",
    )


@app.get("/health")
async def health_check(
    sources: bool = Query(
        default=False,
        description=(
            "When true, probe external data APIs with a short timeout. "
            "Default is false so /health stays a fast liveness check."
        ),
    ),
) -> dict[str, Any]:
    """Fast platform liveness. Optional ``sources=true`` for upstream probes."""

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

    return {
        "status": overall,
        "checks": checks,
        "database": database,
        "garage": garage,
        "scorpio": scorpio,
        "catalog": catalog,
        "map_layers": map_layers,
        "dataspace": platforms["dataspace"],
        "sources": source_rows,
        "sources_probed": sources,
    }
