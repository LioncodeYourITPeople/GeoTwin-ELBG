"""Twin Manager self-description (GET /api/twin) — twin-manager.v2."""

from __future__ import annotations

from typing import Any

from auth.config import get_auth_settings
from broker.context import GEOTWIN_ENTITY_TYPES
from catalog.dcat import get_catalog_settings
from sources.pilot_regions import PILOT_REGIONS

from app.core.config import get_settings

TWIN_API_VERSION = "twin-manager.v2"
TWIN_ID = "geotwin-elbg"
TWIN_NAME = "GeoTwin-ELBG"
TWIN_DESCRIPTION = (
    "Environmental-health Local Digital Twin for Nestos (GR) and Sandanski (BG)"
)

# Declared capabilities matching Interface.md §6 that this platform implements.
TWIN_CAPABILITIES: tuple[str, ...] = (
    "health",
    "platform",
    "sources",
    "pipelines",
    "ngsi-ld",
    "catalog",
    "map",
    "ml",
    "jobs",
    "scenarios",
    "sensitivity",
    "governance",
    "sharing",
    "files",
    "alerts",
    "users",
    "privacy",
)


def build_twin_descriptor() -> dict[str, Any]:
    settings = get_settings()
    auth = get_auth_settings()
    catalog = get_catalog_settings()
    base_url = catalog.api_public_url.rstrip("/")
    audience = auth.keycloak_audience or "account"

    return {
        "id": TWIN_ID,
        "name": TWIN_NAME,
        "version": settings.api_version,
        "description": TWIN_DESCRIPTION,
        "apiVersion": TWIN_API_VERSION,
        "baseUrl": base_url,
        "docsUrl": f"{base_url}/docs",
        "pilots": [
            {
                "id": region.region_id,
                "name": region.municipality,
                "country": str(region.country_code),
                "bbox": list(region.bbox.as_tuple()),
            }
            for region in PILOT_REGIONS
        ],
        "auth": {
            "type": "oidc",
            "issuerUrls": [auth.issuer_for_realm(realm) for realm in auth.realms],
            "clientId": auth.keycloak_dashboard_client_id,
            "audience": audience,
            "loginPath": "/api/tm/auth/login",
            "refreshPath": "/api/tm/auth/refresh",
        },
        "capabilities": list(TWIN_CAPABILITIES),
        "entityTypes": list(GEOTWIN_ENTITY_TYPES),
        "links": {
            "health": "/health",
            "openapi": "/openapi.json",
            "catalog": "/catalog.jsonld",
            "dashboard": settings.dashboard_public_url.rstrip("/"),
            "twin": "/api/twin",
            "tmBase": "/api/tm",
        },
    }
