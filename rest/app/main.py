from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import json
from typing import Any

from fastapi import FastAPI, Response
from fastapi.responses import HTMLResponse

from fastapi.middleware.cors import CORSMiddleware

from db.session import ping_database
from broker.service import broker_is_configured, ping_broker
from files.service import garage_is_configured, ping_garage
from sources.health import check_all_sources_report

from app.core.config import get_settings
from app.infra_portal import render_infra_portal_html
from app.platform_health import check_platform_dependencies
from app.routers.broker import router as broker_router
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
from app.routers.ogc import router as ogc_router
from app.routers.platform import router as platform_router
from app.routers.proposals import router as proposals_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    yield


settings = get_settings()

app = FastAPI(
    title="GeoTwin API",
    description="Local Digital Twin backend API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(me_router, prefix="/api", tags=["user"])
app.include_router(ngsi_ld_router, prefix="/api")
app.include_router(broker_router, prefix="/api")
app.include_router(files_router, prefix="/api")
app.include_router(pipelines_router, prefix="/api")
app.include_router(ml_router, prefix="/api")
app.include_router(scenarios_router, prefix="/api")
app.include_router(sources_router, prefix="/api")
app.include_router(layers_router, prefix="/api")
app.include_router(catalog_router, prefix="/api")
app.include_router(open_data_router, prefix="/api")
app.include_router(ogc_router, prefix="/api")
app.include_router(platform_router, prefix="/api")
app.include_router(proposals_router, prefix="/api")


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
async def health_check() -> dict[str, Any]:
    payload: dict[str, Any] = {"status": "ok"}
    try:
        await ping_database()
        payload["database"] = "ok"
    except Exception:
        payload["database"] = "unavailable"
    if garage_is_configured():
        try:
            await ping_garage()
            payload["garage"] = "ok"
        except Exception:
            payload["garage"] = "unavailable"
    else:
        payload["garage"] = "not_configured"
    if broker_is_configured():
        try:
            await ping_broker()
            payload["scorpio"] = "ok"
        except Exception:
            payload["scorpio"] = "unavailable"
    else:
        payload["scorpio"] = "not_configured"
    try:
        check_catalog_health()
        payload["catalog"] = "ok"
    except Exception:
        payload["catalog"] = "unavailable"
    try:
        import httpx

        from catalog.ogc import get_ogc_settings

        geoserver_url = get_ogc_settings().geoserver_url.rstrip("/")
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{geoserver_url}/geoserver/web/")
            response.raise_for_status()
        payload["geoserver"] = "ok"
    except Exception:
        payload["geoserver"] = "unavailable"
    platforms = await check_platform_dependencies()
    payload["edc"] = platforms["edc"]
    payload["sources"] = await check_all_sources_report()
    return payload
