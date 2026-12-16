import os

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import json
from typing import Any

from geotwin_paths import apply_vendor_env

apply_vendor_env()

from fastapi import FastAPI, Response
from fastapi.responses import HTMLResponse

from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.infra_portal import render_infra_portal_html
from app.middleware.access_audit import AccessAuditMiddleware
from app.middleware.access_log import AccessLogMiddleware
from app.routers.admin_audit import router as admin_audit_router
from app.routers.alerts import router as alerts_router
from app.routers.auth import router as auth_router
from app.routers.broker import router as broker_router
from app.routers.compliance import router as compliance_router
from app.routers.files import router as files_router
from app.routers.jobs import router as jobs_router
from app.routers.layers import router as layers_router
from app.routers.me import router as me_router
from app.routers.ngsi_ld import router as ngsi_ld_router
from app.routers.ml import router as ml_router
from app.routers.scenarios import router as scenarios_router
from app.routers.pipelines import router as pipelines_router
from app.routers.sources import router as sources_router
from app.routers.catalog import catalog_jsonld, router as catalog_router
from app.routers.open_data import router as open_data_router
from app.routers.map import router as map_router
from app.routers.platform import router as platform_router
from app.routers.privacy import router as privacy_router
from app.routers.proposals import router as proposals_router
from app.routers.sharing import router as sharing_router
from app.routers.municipal_pois import router as municipal_pois_router
from app.routers.root_health import router as root_health_router
from app.tm.router import build_tm_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    from emails.wiring import apply_messaging_wiring
    from vendor.jobs.fastapi import open_jobs
    from tasks.app import get_app

    apply_messaging_wiring()
    async with open_jobs(get_app()):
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

if settings.twin_manager_enabled:
    app.include_router(build_tm_router())
else:
    app.include_router(root_health_router)

app.include_router(auth_router, prefix="/api")
app.include_router(me_router, prefix="/api", tags=["user"])
app.include_router(privacy_router, prefix="/api")
app.include_router(compliance_router, prefix="/api")
app.include_router(admin_audit_router, prefix="/api")
app.include_router(alerts_router, prefix="/api")
app.include_router(ngsi_ld_router, prefix="/api")
app.include_router(broker_router, prefix="/api")
app.include_router(files_router, prefix="/api")
app.include_router(jobs_router, prefix="/api")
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
app.include_router(municipal_pois_router, prefix="/api")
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
