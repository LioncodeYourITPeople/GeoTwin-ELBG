from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI

from fastapi.middleware.cors import CORSMiddleware

from db.session import ping_database
from broker.service import broker_is_configured, ping_broker
from files.service import garage_is_configured, ping_garage
from sources.health import check_all_sources_report

from app.core.config import get_settings
from app.platform_health import check_platform_dependencies
from app.routers.broker import router as broker_router
from app.routers.files import router as files_router
from app.routers.layers import router as layers_router
from app.routers.me import router as me_router
from app.routers.ngsi_ld import router as ngsi_ld_router
from app.routers.pipelines import router as pipelines_router
from app.routers.platform import router as platform_router
from app.routers.sources import router as sources_router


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
app.include_router(sources_router, prefix="/api")
app.include_router(layers_router, prefix="/api")
app.include_router(platform_router, prefix="/api")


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
    platforms = await check_platform_dependencies()
    payload["ckan"] = platforms["ckan"]
    payload["edc"] = platforms["edc"]
    payload["sources"] = await check_all_sources_report()
    return payload
