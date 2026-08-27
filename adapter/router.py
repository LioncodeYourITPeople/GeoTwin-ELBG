"""Assemble the twin-manager.v2 FastAPI router from capability handlers."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter

from adapter.auth import mount_auth
from adapter.alerts import mount_alerts
from adapter.catalog import mount_catalog
from adapter.context import has_method
from adapter.descriptor import mount_descriptor
from adapter.files import mount_files
from adapter.governance import mount_governance
from adapter.health import mount_health
from adapter.http import bind
from adapter.jobs import mount_jobs
from adapter.map import mount_map
from adapter.ml import mount_ml
from adapter.ngsi_ld import mount_ngsi_ld
from adapter.paths import API_VERSION
from adapter.pipelines import mount_pipelines
from adapter.platform import mount_platform
from adapter.privacy import mount_privacy
from adapter.scenarios import mount_scenarios
from adapter.sensitivity import mount_sensitivity
from adapter.sharing import mount_sharing
from adapter.sources import mount_sources
from adapter.users import mount_users

OPTIONAL_CAPABILITIES: tuple[tuple[str, str], ...] = (
    ("catalog", "catalog"),
    ("map", "map"),
    ("files", "files"),
    ("alerts", "alerts"),
    ("ml", "ml"),
    ("jobs", "jobs"),
    ("scenarios", "scenarios"),
    ("sensitivity", "sensitivity"),
    ("governance", "governance"),
    ("sharing", "sharing"),
    ("users", "users"),
    ("privacy", "privacy"),
)


def _require(name: str, value: Any) -> Any:
    if value is None:
        raise TypeError(
            f"create_router() missing required handler {name!r}. "
            "Required groups: health, auth, platform, sources, pipelines, ngsi_ld."
        )
    return value


def derive_capabilities(**optional: Any) -> list[str]:
    caps = ["health", "platform", "sources", "pipelines", "ngsi-ld"]
    for cap_name, kw in OPTIONAL_CAPABILITIES:
        if optional.get(kw) is not None:
            caps.append(cap_name)
    return caps


def create_router(
    *,
    descriptor: dict[str, Any],
    authenticate: Callable[..., Any],
    health: Any,
    auth: Any,
    platform: Any,
    sources: Any,
    pipelines: Any,
    ngsi_ld: Any,
    catalog: Any | None = None,
    map: Any | None = None,
    files: Any | None = None,
    alerts: Any | None = None,
    ml: Any | None = None,
    jobs: Any | None = None,
    scenarios: Any | None = None,
    sensitivity: Any | None = None,
    governance: Any | None = None,
    sharing: Any | None = None,
    users: Any | None = None,
    privacy: Any | None = None,
) -> APIRouter:
    """Return an APIRouter with v2 management routes for the given handlers.

    Omit optional capability kwargs to leave those paths unmounted (404).
    """
    health = _require("health", health)
    auth = _require("auth", auth)
    platform = _require("platform", platform)
    sources = _require("sources", sources)
    pipelines = _require("pipelines", pipelines)
    ngsi_ld = _require("ngsi_ld", ngsi_ld)
    if not has_method(auth, "login"):
        raise TypeError("auth handler must implement login()")

    capabilities = derive_capabilities(
        catalog=catalog,
        map=map,
        files=files,
        alerts=alerts,
        ml=ml,
        jobs=jobs,
        scenarios=scenarios,
        sensitivity=sensitivity,
        governance=governance,
        sharing=sharing,
        users=users,
        privacy=privacy,
    )
    desc = {
        **descriptor,
        "apiVersion": API_VERSION,
        "capabilities": capabilities,
        "links": {
            **(descriptor.get("links") or {}),
            "tmBase": "/api/tm",
        },
    }

    router = APIRouter()
    add = bind(router, authenticate)

    mount_health(add, health)
    mount_descriptor(add, desc)
    mount_auth(add, auth)
    mount_platform(add, platform)
    mount_sources(add, sources)
    mount_pipelines(add, pipelines)
    mount_ngsi_ld(add, ngsi_ld)

    if catalog is not None:
        mount_catalog(add, catalog)
    if map is not None:
        mount_map(add, map)
    if files is not None:
        mount_files(add, files)
    if alerts is not None:
        mount_alerts(add, alerts)
    if ml is not None:
        mount_ml(add, ml)
    if jobs is not None:
        mount_jobs(add, jobs)
    if scenarios is not None:
        mount_scenarios(add, scenarios)
    if sensitivity is not None:
        mount_sensitivity(add, sensitivity)
    if governance is not None:
        mount_governance(add, governance)
    if sharing is not None:
        mount_sharing(add, sharing)
    if users is not None:
        mount_users(add, users)
    if privacy is not None:
        mount_privacy(add, privacy)

    return router
