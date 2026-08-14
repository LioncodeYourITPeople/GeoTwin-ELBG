"""Twin Manager v2 management surface under ``/api/tm/…``.

Thin adapters over the same services/handlers used by product ``/api/…`` routes.
Product response shapes stay unchanged; management routes return normative v2
envelopes (see twin-manager ``docs/contract/v2.md``).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases
from broker.historization import count_observations_by_entity_type
from broker.service import broker_is_configured, ping_broker
from catalog.map_layers import get_map_layer, layer_to_dict
from files.service import garage_is_configured
from map.facility_alerts import DEFAULT_ALERT_MAX_AGE_HOURS, fetch_active_alerts
from pipelines.run import list_graph_names
from sources.health import check_source
from sources.pilot_regions import PILOT_REGIONS
from sources.registry import external_api_sources, get_reference

from app.data_health import build_platform_data_health
from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAdmin, RequireAuthenticated, RequireOperator
from app.municipal_reports import generate_municipal_report, list_municipal_reports
from app.platform_analytics import (
    ANALYTICS_WINDOW_DAYS,
    DEFAULT_ANALYTICS_WINDOW_DAYS,
    build_platform_analytics,
    resolve_analytics_window_days,
)
from app.platform_health import check_platform_dependencies
from app.platform_overview import build_platform_overview
from app.routers import alerts as alerts_mod
from app.routers import broker as broker_mod
from app.routers import catalog as catalog_mod
from app.routers import ml as ml_mod
from app.routers import ngsi_ld as ngsi_ld_mod
from app.routers import pipelines as pipelines_mod
from app.routers import platform as platform_mod
from app.routers import proposals as proposals_mod
from app.routers import scenarios as scenarios_mod
from app.routers import sharing as sharing_mod
from app.routers import sources as sources_mod
from app.routers.admin_audit import router as admin_audit_router
from app.routers.alerts import router as alerts_router
from app.routers.auth import twin_manager_login, twin_manager_refresh
from app.routers.broker import router as broker_router
from app.routers.catalog import router as catalog_router
from app.routers.compliance import router as compliance_router
from app.routers.files import router as files_router
from app.routers.layers import router as layers_router
from app.routers.map import list_map_layers
from app.routers.map import router as map_router
from app.routers.me import router as me_router
from app.routers.ml import router as ml_router
from app.routers.ngsi_ld import router as ngsi_ld_router
from app.routers.pipelines import BackfillRequest, router as pipelines_router
from app.routers.platform import router as platform_router
from app.routers.privacy import router as privacy_router
from app.routers.proposals import router as proposals_router
from app.routers.scenarios import router as scenarios_router
from app.routers.sharing import router as sharing_router
from app.routers.sources import router as sources_router
from app.schemas.auth import (
    TwinLoginRequest,
    TwinLoginResponse,
    TwinRefreshRequest,
)
from app.schemas.ml import (
    BuildDatasetRequest,
    InferenceRunRequest,
    LstmPathsRequest,
    LstmTuneRequest,
    PromoteModelRequest,
    RandomForestPathsRequest,
    ScoreRandomForestRequest,
    TrainLstmRequest,
    TrainRandomForestRequest,
)
from app.schemas.proposals import CreateProposalRequest, DecideProposalRequest
from app.schemas.scenarios import ScenarioCompareRequest, ScenarioRunRequest
from app.schemas.sharing import (
    CreateShareRequestBody,
    DecideShareRequestBody,
    RevokeGrantBody,
)
from app.tm_normalize import (
    alert_id_from_raw,
    coords_from_entity,
    dump,
    entity_name,
    entity_pilot,
    iso_now,
    map_overall_status,
    metric_from_entity,
    pick,
    tm_sensitivity_request_from_body,
    to_tm_alert,
    to_tm_analytics_components,
    to_tm_dataset,
    to_tm_map_layer,
    to_tm_observation,
    to_tm_proposal,
    to_tm_scenario_run,
    to_tm_sensitivity_run,
    to_tm_share_grant,
    to_tm_share_request,
)

router = APIRouter(tags=["twin-manager"])

# Process-local alert ack/dismiss state (best-effort for Manager UX).
_ALERT_STATE: dict[str, dict[str, Any]] = {}


def _parse_iso_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def _resolve_tm_analytics_days(
    days: int | None,
    from_: str | None,
    to: str | None,
) -> int:
    """Resolve analytics window from contract ``from``/``to`` or legacy ``days``."""
    if from_ is not None or to is not None:
        end = _parse_iso_datetime(to) if to else datetime.now(UTC)
        start = (
            _parse_iso_datetime(from_)
            if from_
            else end - timedelta(days=DEFAULT_ANALYTICS_WINDOW_DAYS - 1)
        )
        if end < start:
            raise ValueError("to must be greater than or equal to from")
        span = max(1, (end.date() - start.date()).days + 1)
        return min(ANALYTICS_WINDOW_DAYS, key=lambda allowed: abs(allowed - span))
    return resolve_analytics_window_days(
        days if days is not None else DEFAULT_ANALYTICS_WINDOW_DAYS
    )


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


@router.post("/auth/login", response_model=TwinLoginResponse, summary="Twin Manager password login")
def tm_login(body: TwinLoginRequest) -> TwinLoginResponse:
    return twin_manager_login(body)


@router.post("/auth/refresh", response_model=TwinLoginResponse, summary="Twin Manager token refresh")
def tm_refresh(body: TwinRefreshRequest) -> TwinLoginResponse:
    return twin_manager_refresh(body)


# ---------------------------------------------------------------------------
# Platform
# ---------------------------------------------------------------------------


async def _broker_status() -> str:
    if not broker_is_configured():
        return "degraded"
    try:
        await ping_broker()
        return "ok"
    except Exception:
        return "error"


@router.get("/platform/status")
async def tm_platform_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    status_map = await check_platform_dependencies()
    dataspace = status_map.get("dataspace")
    ds = dataspace if isinstance(dataspace, dict) else {}
    broker_st = await _broker_status()
    aggregate = map_overall_status(str(ds.get("status") or "ok"))
    if broker_st == "error":
        aggregate = "error"
    elif broker_st == "degraded" and aggregate == "ok":
        aggregate = "degraded"
    return {
        "status": aggregate,
        "dataspace": ds,
        "broker": {"status": broker_st},
        "features": {"ml": True, "sharing": True, "scenarios": True},
    }


@router.get("/platform/overview")
async def tm_platform_overview(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    overview = await build_platform_overview(session)
    historized = await count_observations_by_entity_type(session)
    observations = sum(historized.values()) if historized else 0

    entity_live = 0
    for group in overview.groups:
        if group.id == "entities":
            for row in group.rows:
                raw = str(row.value)
                if "live" in raw:
                    try:
                        entity_live += int(raw.split("live", 1)[0].strip().split()[-1])
                    except (ValueError, IndexError):
                        pass

    alert_total = 0
    try:
        records = await fetch_active_alerts(session, max_age_hours=DEFAULT_ALERT_MAX_AGE_HOURS)
        alert_total = len(
            [r for r in records if alert_id_from_raw(r) not in _ALERT_STATE or not _ALERT_STATE[alert_id_from_raw(r)].get("dismissedAt")]
        )
    except Exception:
        alert_total = 0

    open_proposals = 0
    try:
        from ml.governance.proposals import list_proposals

        rows = await list_proposals(session, status="pending_review", limit=200)
        open_proposals = len(rows)
    except Exception:
        open_proposals = 0

    pipeline_count = max(0, len(list_graph_names()) - 1)
    source_count = len(list(external_api_sources()))

    metrics = [
        {"id": "entities", "label": "Entities (live)", "value": entity_live},
        {"id": "observations", "label": "Historized observations", "value": observations},
        {"id": "alerts", "label": "Active alerts", "value": alert_total},
        {"id": "proposals", "label": "Open proposals", "value": open_proposals},
        {"id": "pipelines", "label": "Pipeline graphs", "value": pipeline_count},
        {"id": "sources", "label": "Sources", "value": source_count},
    ]
    return {
        "metrics": metrics,
        "updatedAt": iso_now(),
    }


@router.get("/platform/data-health")
async def tm_platform_data_health(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    report = await build_platform_data_health(session, user)
    product = platform_mod._data_health_response(report)
    payload = dump(product)
    feeds = [
        {
            "id": check["id"],
            "label": check["label"],
            "status": map_overall_status(check.get("status")),
            "detail": check.get("detail"),
        }
        for check in payload.get("checks") or []
    ]
    return {
        "status": map_overall_status(payload.get("overall")),
        "feeds": feeds,
        "historization": {"status": "ok"},
        "pipelines": {
            "status": map_overall_status(payload.get("overall")),
        },
        "overall": payload.get("overall"),
        "checked_at": payload.get("checked_at"),
        "checks": payload.get("checks"),
        "pilots": payload.get("pilots"),
        "scenario_ready": payload.get("scenario_ready"),
        "summary": payload.get("summary"),
    }


@router.get("/platform/options")
async def tm_platform_options(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    """Closed enums for Twin Manager forms (pilots, metrics, stages, …)."""
    from auth.keycloak_roles import GEOTWIN_REALM_ROLES
    from broker.context import GEOTWIN_ENTITY_TYPES
    from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK, ModelStage
    from app.routers.pipelines import _GRAPH_DESCRIPTIONS

    _ENTITY_LABELS = {
        "AirQualityObserved": "Air quality observed",
        "WeatherObserved": "Weather observed",
        "PointOfInterest": "Point of interest",
    }

    graphs = [name for name in list_graph_names() if name != "all"]
    return {
        "pilots": [
            {
                "id": region.region_id,
                "label": region.municipality,
                "description": f"{region.country_code} pilot",
            }
            for region in PILOT_REGIONS
        ],
        "entityTypes": [
            {"id": t, "label": _ENTITY_LABELS.get(t, t)} for t in GEOTWIN_ENTITY_TYPES
        ],
        "mapMetrics": [
            {"id": "pm25", "label": "PM2.5"},
            {"id": "pm10", "label": "PM10"},
            {"id": "no2", "label": "NO₂"},
            {"id": "o3", "label": "O₃"},
            {"id": "so2", "label": "SO₂"},
        ],
        "mapIndicators": [
            {"id": "ndvi", "label": "Vegetation index (NDVI)"},
            {"id": "no2", "label": "Nitrogen dioxide (NO₂)"},
            {"id": "aerosol", "label": "Aerosol optical depth"},
            {"id": "lst", "label": "Land surface temperature"},
        ],
        "pipelineGraphs": [
            {
                "id": g,
                "label": g.replace("_", " "),
                "description": _GRAPH_DESCRIPTIONS.get(g),
            }
            for g in graphs
        ],
        "mlModels": [
            {"id": MODEL_LSTM_FORECAST, "label": "LSTM pollution forecast"},
            {"id": MODEL_RANDOM_FOREST_RISK, "label": "Random Forest risk"},
        ],
        "mlStages": [
            {"id": ModelStage.STAGING.value, "label": "Staging"},
            {"id": ModelStage.PRODUCTION.value, "label": "Production"},
            {"id": ModelStage.ARCHIVED.value, "label": "Archived"},
        ],
        "reportTypes": [
            {"id": "municipal-summary", "label": "Municipal summary"},
        ],
        "scenarioMethods": [
            {"id": "what_if", "label": "What-if"},
        ],
        "sensitivityMethods": [
            {"id": "oat", "label": "One-at-a-time (OAT)"},
            {"id": "sobol", "label": "Sobol"},
        ],
        "sensitivityParameters": [
            {
                "id": "traffic_reduction",
                "label": "Traffic reduction",
                "description": "Percent cut in traffic / mobility proxy",
                "low": 0,
                "high": 40,
                "baseline": 0,
                "unit": "%",
            },
            {
                "id": "greening",
                "label": "Greening",
                "description": "Vegetation / greening percent lever",
                "low": 0,
                "high": 40,
                "baseline": 0,
                "unit": "%",
            },
            {
                "id": "industrial_reduction",
                "label": "Industrial reduction",
                "description": "Percent cut in industrial emissions proxy",
                "low": 0,
                "high": 40,
                "baseline": 0,
                "unit": "%",
            },
        ],
        "sensitivityOutputMetrics": [
            {"id": "delta_pm25_pct", "label": "Δ PM2.5 (%)"},
            {"id": "delta_no2_pct", "label": "Δ NO₂ (%)"},
            {"id": "delta_pm25", "label": "Δ PM2.5 (absolute)"},
            {"id": "delta_no2", "label": "Δ NO₂ (absolute)"},
            {"id": "pm25", "label": "PM2.5 (alias → Δ %)"},
            {"id": "no2", "label": "NO₂ (alias → Δ %)"},
        ],
        "scenarioInterventionTypes": [
            {
                "id": "traffic_reduction",
                "label": "Traffic reduction",
                "requiresGeometry": True,
            },
            {
                "id": "greening",
                "label": "Greening / tree planting",
                "requiresGeometry": True,
            },
            {
                "id": "industrial_reduction",
                "label": "Industrial reduction",
                "requiresGeometry": True,
            },
            {
                "id": "road_closure",
                "label": "Road closure",
                "requiresGeometry": True,
            },
        ],
        "roles": [
            {
                "id": "admin",
                "label": "Admin",
                "description": next(
                    (r["description"] for r in GEOTWIN_REALM_ROLES if r["name"] == "admin"),
                    None,
                ),
            },
            {
                "id": "municipal-employee",
                "label": "Municipal employee",
                "description": next(
                    (
                        r["description"]
                        for r in GEOTWIN_REALM_ROLES
                        if r["name"] == "municipal-employee"
                    ),
                    None,
                ),
            },
            {
                "id": "researcher",
                "label": "Researcher",
                "description": next(
                    (r["description"] for r in GEOTWIN_REALM_ROLES if r["name"] == "researcher"),
                    None,
                ),
            },
        ],
    }


@router.get("/platform/analytics")
async def tm_platform_analytics(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    days: int | None = Query(default=None),
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = Query(default=None),
) -> dict[str, Any]:
    try:
        window_days = _resolve_tm_analytics_days(days, from_, to)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    analytics = await build_platform_analytics(session, user, days=window_days)
    raw = dump(analytics)
    return {
        "components": to_tm_analytics_components(raw),
        "updatedAt": iso_now(),
    }


@router.get("/platform/reports")
async def tm_platform_reports(
    user: Annotated[User, Depends(RequireAuthenticated)],
    pilot_case: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    reports = await list_municipal_reports(user, pilot_case=pilot_case, limit=limit)
    items = []
    for entry in reports.items:
        raw = dump(entry)
        items.append(
            {
                "id": raw.get("report_id") or raw.get("id"),
                "title": raw.get("municipality") or raw.get("report_type") or "Report",
                "createdAt": raw.get("generated_at"),
                "status": "ready",
                "href": f"/api/tm/files/{raw.get('storage_key')}" if raw.get("storage_key") else None,
                **raw,
            }
        )
    return {"items": items}


class TmReportGenerateBody(BaseModel):
    type: str | None = None
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
    pilot_case: str | None = None

    model_config = {"populate_by_name": True}


@router.post("/platform/reports/generate")
async def tm_platform_reports_generate(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    body: TmReportGenerateBody | None = None,
    pilot_case: str | None = Query(default=None),
) -> dict[str, Any]:
    from auth.pilot_scope import can_export_reports

    if not can_export_reports(user):
        raise HTTPException(status_code=403, detail="Report generation not permitted")
    pilot = (body.pilot_case if body else None) or pilot_case
    try:
        entry = await generate_municipal_report(session, user, pilot_case=pilot)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    raw = dump(entry)
    return {
        "accepted": True,
        "reportId": raw.get("report_id"),
        "status": "ready",
        **raw,
    }


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------


@router.get("/sources")
async def tm_list_sources(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await sources_mod.list_sources(_user=_user)
    items = []
    for src in product.sources:
        raw = dump(src)
        items.append(
            {
                "id": raw["id"],
                "name": raw["name"],
                "kind": "http",
                "enabled": bool(raw.get("configured", True)),
                **raw,
            }
        )
    return {"items": items}


@router.get("/sources/registry")
async def tm_sources_registry(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    refs = await sources_mod.list_source_registry(_user=_user)
    return {"items": [dump(ref) for ref in refs]}


@router.get("/sources/{source_id}/health")
async def tm_source_health(
    source_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    ref = get_reference(source_id)
    if ref is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown source: {source_id}")
    health = await check_source(source_id)
    if not health.configured:
        src_status = "error"
    elif health.reachable is False:
        src_status = "degraded"
    elif health.reachable is True:
        src_status = "ok"
    else:
        src_status = "ok"
    return {
        "id": source_id,
        "status": src_status,
        "checkedAt": iso_now(),
        "detail": health.detail,
        "configured": health.configured,
        "reachable": health.reachable,
        "name": ref.name,
    }


# ---------------------------------------------------------------------------
# Pipelines
# ---------------------------------------------------------------------------


@router.get("/pipelines")
async def tm_list_pipelines(
    _user: Annotated[User, Depends(RequireAdmin)],
) -> dict[str, Any]:
    product = await pipelines_mod.list_pipelines(_user=_user)
    return {"items": [dump(g) for g in product.graphs]}


class TmBackfillBody(BaseModel):
    graph: str | None = None
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
    until: datetime | None = None
    end: datetime | None = None
    sources: list[str] | None = None
    resume: bool = True
    build_dataset: bool = False
    dataset_output: str | None = None

    model_config = {"populate_by_name": True}


@router.post("/pipelines/backfill")
async def tm_pipelines_backfill(
    body: TmBackfillBody,
    user: Annotated[User, Depends(RequireAdmin)],
) -> dict[str, Any]:
    until = body.until
    end = body.end
    if body.from_ and until is None:
        until = datetime.fromisoformat(body.from_.replace("Z", "+00:00"))
    if body.to and end is None:
        end = datetime.fromisoformat(body.to.replace("Z", "+00:00"))

    sources = body.sources
    if not sources and body.graph and body.graph != "all":
        sources = ["all"]

    product_body = BackfillRequest(
        until=until,
        end=end,
        sources=sources or ["all"],  # type: ignore[arg-type]
        resume=body.resume,
        build_dataset=body.build_dataset,
        dataset_output=body.dataset_output,
    )
    result = await pipelines_mod.backfill_sources(body=product_body, _user=user)
    raw = dump(result)
    return {
        "accepted": True,
        "graph": body.graph or "all",
        "from": body.from_,
        "to": body.to,
        **raw,
    }


@router.post("/pipelines/{graph_name}")
async def tm_run_pipeline(
    graph_name: str,
    user: Annotated[User, Depends(RequireAdmin)],
) -> dict[str, Any]:
    result = await pipelines_mod.run_pipeline(graph_name=graph_name, _user=user)
    raw = dump(result)
    return {"accepted": True, "graph": graph_name, **raw}


# ---------------------------------------------------------------------------
# NGSI-LD
# ---------------------------------------------------------------------------


@router.get("/ngsi-ld/entities")
async def tm_list_entities(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    type: str | None = None,
    id: str | None = None,
    attrs: str | None = None,
    q: str | None = None,
    limit: int | None = Query(default=20, ge=1),
    offset: int | None = Query(default=None, ge=0),
    geometry: str | None = None,
    georel: str | None = None,
    coordinates: str | None = None,
    geoproperty: str | None = None,
    timerel: str | None = None,
    timeAt: str | None = None,
    endTimeAt: str | None = None,
) -> dict[str, Any]:
    entities = await broker_mod.list_entities(
        user=user,
        session=session,
        type=type,
        id=id,
        attrs=attrs,
        q=q,
        limit=limit,
        offset=offset,
        geometry=geometry,
        georel=georel,
        coordinates=coordinates,
        geoproperty=geoproperty,
        timerel=timerel,
        timeAt=timeAt,
        endTimeAt=endTimeAt,
    )
    return {"items": entities, "total": len(entities)}


@router.get("/ngsi-ld/historization")
async def tm_historization(
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await ngsi_ld_mod.read_historization_status(_user=user)
    raw = dump(product)
    components = [raw.get("timescale"), raw.get("postgis")]
    if any(c in {"unavailable", "error"} for c in components if isinstance(c, str)):
        aggregate = "error"
    elif any(c in {"degraded", "not_configured"} for c in components if isinstance(c, str)):
        aggregate = "degraded"
    else:
        aggregate = "ok"
    return {"status": aggregate, **raw}


@router.get("/ngsi-ld/subscriptions")
async def tm_list_subscriptions(
    user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int | None = Query(default=20, ge=1),
    offset: int | None = Query(default=None, ge=0),
) -> dict[str, Any]:
    subs = await broker_mod.list_subscriptions(_user=user, limit=limit, offset=offset)
    return {"items": subs, "total": len(subs)}


@router.post("/ngsi-ld/subscriptions/bootstrap")
async def tm_subscriptions_bootstrap(
    user: Annotated[User, Depends(RequireAdmin)],
) -> dict[str, Any]:
    product = await ngsi_ld_mod.bootstrap_subscriptions(_user=user)
    raw = dump(product)
    return {
        "registered": raw.get("registered", 0),
        "callbackUrl": raw.get("callback_url") or raw.get("callbackUrl"),
        **raw,
    }


@router.get("/ngsi-ld/observations")
async def tm_observations(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    type: str | None = None,
    pilotCase: str | None = None,
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    product = await ngsi_ld_mod.read_observations(
        user=user,
        session=session,
        entity_type=type,
        pilot_case=pilotCase,
        since=from_,
        until=to,
        limit=limit,
        offset=offset,
    )
    raw = dump(product)
    items = [to_tm_observation(dump(item) if not isinstance(item, dict) else item) for item in (raw.get("items") or [])]
    return {
        "items": items,
        "total": raw.get("total", len(items)),
        "limit": raw.get("limit", limit),
        "offset": raw.get("offset", offset),
    }


@router.get("/ngsi-ld/observations/summary")
async def tm_observations_summary(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    product = await ngsi_ld_mod.read_observations_summary(user=user, session=session)
    raw = dump(product)
    by_type = []
    for row in raw.get("by_type") or []:
        if not isinstance(row, dict):
            row = dump(row)
        by_type.append(
            {
                "entityType": pick(row, "entity_type", "entityType"),
                "count": pick(row, "count"),
                "latestObservedAt": pick(row, "latest_observed_at", "latestObservedAt"),
                **row,
            }
        )
    return {
        "total": raw.get("total", 0),
        "byType": by_type,
        "pilotCases": raw.get("pilot_cases") or raw.get("pilotCases") or [],
        **raw,
    }


@router.post("/ngsi-ld/seed")
async def tm_seed(
    user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, Any]:
    product = await ngsi_ld_mod.seed_entities(_user=user)
    raw = dump(product)
    return {
        "seeded": raw.get("seeded", 0),
        "entityIds": raw.get("entity_ids") or raw.get("entityIds") or [],
        **raw,
    }


@router.post("/ngsi-ld/flow-test")
async def tm_flow_test(
    user: Annotated[User, Depends(RequireAdmin)],
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    product = await ngsi_ld_mod.run_flow_test(_user=user, session=session)
    raw = dump(product)
    return {
        "startedAt": pick(raw, "started_at", "startedAt"),
        "finishedAt": pick(raw, "finished_at", "finishedAt"),
        "overall": pick(raw, "overall"),
        "steps": pick(raw, "steps", default=[]),
        "entitiesSeeded": pick(raw, "entities_seeded", "entitiesSeeded"),
        "subscriptionsRegistered": pick(raw, "subscriptions_registered", "subscriptionsRegistered"),
        **raw,
    }


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------


async def _collect_tm_alerts(
    user: User,
    session: AsyncSession,
    *,
    max_age_hours: int,
    include_dismissed: bool = False,
) -> list[dict[str, Any]]:
    product = await alerts_mod.list_active_alerts(
        user=user,
        session=session,
        max_age_hours=max_age_hours,
    )
    items: list[dict[str, Any]] = []
    for alert in product.items:
        raw = dump(alert)
        alert_id = alert_id_from_raw(raw)
        state = _ALERT_STATE.get(alert_id) or {}
        if state.get("dismissedAt") and not include_dismissed:
            continue
        items.append(to_tm_alert(raw, overrides=state))
    return items


@router.get("/alerts/active")
async def tm_alerts_active(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    max_age_hours: int = Query(DEFAULT_ALERT_MAX_AGE_HOURS, ge=1, le=168),
) -> dict[str, Any]:
    items = await _collect_tm_alerts(user, session, max_age_hours=max_age_hours)
    return {"items": items, "total": len(items)}


@router.get("/alerts/{alert_id}")
async def tm_alert_get(
    alert_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    max_age_hours: int = Query(DEFAULT_ALERT_MAX_AGE_HOURS, ge=1, le=168),
) -> dict[str, Any]:
    items = await _collect_tm_alerts(
        user,
        session,
        max_age_hours=max_age_hours,
        include_dismissed=True,
    )
    for item in items:
        if item.get("id") == alert_id:
            return item
    # Also check state-only (dismissed after expiry from source).
    if alert_id in _ALERT_STATE:
        return {"id": alert_id, **_ALERT_STATE[alert_id]}
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")


class TmAlertNoteBody(BaseModel):
    note: str | None = None


@router.post("/alerts/{alert_id}/acknowledge")
async def tm_alert_acknowledge(
    alert_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    body: TmAlertNoteBody | None = None,
) -> dict[str, Any]:
    items = await _collect_tm_alerts(
        user,
        session,
        max_age_hours=DEFAULT_ALERT_MAX_AGE_HOURS,
        include_dismissed=True,
    )
    found = next((item for item in items if item.get("id") == alert_id), None)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    state = {
        **(_ALERT_STATE.get(alert_id) or {}),
        "acknowledgedAt": iso_now(),
        "detail": (body.note if body else None),
    }
    _ALERT_STATE[alert_id] = state
    return to_tm_alert(found, overrides=state)


@router.post("/alerts/{alert_id}/dismiss")
async def tm_alert_dismiss(
    alert_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    body: TmAlertNoteBody | None = None,
) -> dict[str, Any]:
    items = await _collect_tm_alerts(
        user,
        session,
        max_age_hours=DEFAULT_ALERT_MAX_AGE_HOURS,
        include_dismissed=True,
    )
    found = next((item for item in items if item.get("id") == alert_id), None)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    state = {
        **(_ALERT_STATE.get(alert_id) or {}),
        "dismissedAt": iso_now(),
        "detail": (body.note if body else None),
    }
    _ALERT_STATE[alert_id] = state
    return to_tm_alert(found, overrides=state)


@router.post("/alerts/{alert_id}/proposals", status_code=status.HTTP_201_CREATED)
async def tm_alert_create_proposal(
    alert_id: str,
    user: Annotated[User, Depends(RequireOperator)],
    session: AsyncSession = Depends(get_async_session),
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    items = await _collect_tm_alerts(
        user,
        session,
        max_age_hours=DEFAULT_ALERT_MAX_AGE_HOURS,
        include_dismissed=True,
    )
    found = next((item for item in items if item.get("id") == alert_id), None)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    body = body or {}
    request = CreateProposalRequest(
        source_type="inference_alert",
        source_id=alert_id,
        pilot_case=str(found.get("pilotCase") or found.get("pilot_case") or "nestos"),
        title=str(body.get("title") or found.get("title") or f"Alert {alert_id}"),
        summary=str(body.get("summary") or found.get("detail") or ""),
        source_payload=found,
    )
    product = await proposals_mod.create_proposal_route(
        request=request,
        session=session,
        user=user,
    )
    return to_tm_proposal(dump(product))


# ---------------------------------------------------------------------------
# ML
# ---------------------------------------------------------------------------


@router.get("/ml/jobs")
async def tm_ml_jobs(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await ml_mod.list_ml_jobs(_user=_user)
    return {"items": [dump(job) for job in product.jobs]}


class TmMlJobRunBody(BaseModel):
    params: dict[str, Any] = Field(default_factory=dict)
    pilotCases: list[str] | None = None
    pilot_cases: list[str] | None = None


_INFERENCE_JOB_IDS = frozenset({"run-inference", "inference-forecast", "inference-score"})


@router.post("/ml/jobs/{job_id}/run")
async def tm_ml_job_run(
    job_id: str,
    user: Annotated[User, Depends(RequireAdmin)],
    body: TmMlJobRunBody | None = None,
) -> dict[str, Any]:
    known = {job.id for job in (await ml_mod.list_ml_jobs(_user=user)).jobs}
    if job_id not in known:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown job: {job_id}")

    params = dict((body.params if body else None) or {})
    pilots = (body.pilotCases if body else None) or (body.pilot_cases if body else None)
    if pilots:
        params.setdefault("pilot_cases", pilots)

    result: Any
    if job_id == "build-dataset":
        result = await ml_mod.build_dataset(request=BuildDatasetRequest(**params), _user=user)
    elif job_id == "train-lstm":
        result = await ml_mod.train_lstm_model(request=TrainLstmRequest(**params), _user=user)
    elif job_id == "tune-lstm":
        result = await ml_mod.tune_lstm_model(request=LstmTuneRequest(**params), _user=user)
    elif job_id == "evaluate-lstm":
        result = await ml_mod.evaluate_lstm_model(request=LstmPathsRequest(**params), _user=user)
    elif job_id == "backtest-lstm":
        result = await ml_mod.backtest_lstm_model(request=LstmPathsRequest(**params), _user=user)
    elif job_id == "train-random-forest":
        result = await ml_mod.train_random_forest_model(
            request=TrainRandomForestRequest(**params),
            _user=user,
        )
    elif job_id == "evaluate-random-forest":
        result = await ml_mod.evaluate_random_forest_model(
            request=RandomForestPathsRequest(**params),
            _user=user,
        )
    elif job_id == "score-random-forest":
        result = await ml_mod.score_random_forest_model(
            request=ScoreRandomForestRequest(**params),
            _user=user,
        )
    elif job_id == "run-inference":
        result = await ml_mod.run_inference(request=InferenceRunRequest(**params), _user=user)
    elif job_id == "inference-forecast":
        result = await ml_mod.run_inference_forecast(request=InferenceRunRequest(**params), _user=user)
    elif job_id == "inference-score":
        result = await ml_mod.run_inference_score(request=InferenceRunRequest(**params), _user=user)
    else:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown job: {job_id}")

    raw = dump(result)
    run_id = pick(raw, "run_id", "runId")
    return {
        "accepted": True,
        "jobId": job_id,
        "runId": run_id,
        "status": pick(raw, "status", default="ok"),
        **raw,
    }


@router.get("/ml/jobs/{job_id}/runs")
async def tm_ml_job_runs(
    job_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    known = {job.id for job in (await ml_mod.list_ml_jobs(_user=user)).jobs}
    if job_id not in known:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown job: {job_id}")

    items: list[dict[str, Any]] = []
    if job_id in _INFERENCE_JOB_IDS:
        product = await ml_mod.list_inference_run_history(_user=user, limit=limit)
        for run in product.runs:
            raw = dump(run)
            items.append(
                {
                    "runId": pick(raw, "run_id", "runId"),
                    "jobId": job_id,
                    "status": pick(raw, "status"),
                    "startedAt": pick(raw, "started_at", "startedAt"),
                    "finishedAt": pick(raw, "finished_at", "finishedAt"),
                    **raw,
                }
            )
    else:
        product = await ml_mod.list_ml_runs(_user=user, experiment=None, limit=limit)
        for run in product.runs:
            raw = dump(run)
            items.append(
                {
                    "runId": pick(raw, "id", "run_id", "runId"),
                    "jobId": job_id,
                    "status": pick(raw, "status"),
                    "startedAt": pick(raw, "created_at", "startedAt", "started_at"),
                    "finishedAt": pick(raw, "ended_at", "finishedAt", "finished_at"),
                    **raw,
                }
            )
    return {"items": items}


@router.get("/ml/jobs/{job_id}/runs/{run_id}")
async def tm_ml_job_run_detail(
    job_id: str,
    run_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    known = {job.id for job in (await ml_mod.list_ml_jobs(_user=user)).jobs}
    if job_id not in known:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown job: {job_id}")

    if job_id in _INFERENCE_JOB_IDS:
        try:
            detail = await ml_mod.get_inference_run_detail(run_id=run_id, _user=user)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found") from exc
        raw = dump(detail)
        return {
            "runId": pick(raw, "run_id", "runId"),
            "jobId": job_id,
            "status": pick(raw, "status"),
            "startedAt": pick(raw, "started_at", "startedAt"),
            "finishedAt": pick(raw, "finished_at", "finishedAt"),
            "message": None,
            "metrics": pick(raw, "metrics", default={}),
            **raw,
        }

    product = await ml_mod.list_ml_runs(_user=user, experiment=None, limit=500)
    for run in product.runs:
        raw = dump(run)
        if pick(raw, "id", "run_id", "runId") == run_id:
            return {
                "runId": run_id,
                "jobId": job_id,
                "status": pick(raw, "status"),
                "startedAt": pick(raw, "created_at", "startedAt"),
                "finishedAt": pick(raw, "ended_at", "finishedAt"),
                "message": None,
                "metrics": {},
                **raw,
            }
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")


@router.get("/ml/ops/models/{name}/versions")
async def tm_ml_model_versions(
    name: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = 100,
) -> dict[str, Any]:
    product = await ml_mod.list_model_registry_versions(model_name=name, _user=user, limit=limit)
    raw = dump(product)
    items = []
    for ver in raw.get("versions") or []:
        if not isinstance(ver, dict):
            ver = dump(ver)
        items.append(
            {
                "version": pick(ver, "version"),
                "stage": pick(ver, "stage"),
                "runId": pick(ver, "run_id", "runId"),
                "createdAt": pick(ver, "created_at", "createdAt"),
                "metrics": pick(ver, "metrics_summary", "metrics", default={}),
                **ver,
            }
        )
    return {"modelName": name, "items": items, **raw}


@router.post("/ml/ops/models/{name}/versions/{v}/promote")
async def tm_ml_model_promote(
    name: str,
    v: int,
    user: Annotated[User, Depends(RequireAdmin)],
    body: PromoteModelRequest | None = None,
) -> dict[str, Any]:
    request = body or PromoteModelRequest()
    product = await ml_mod.promote_model_registry_version(
        model_name=name,
        version=v,
        request=request,
        user=user,
    )
    raw = dump(product)
    return {
        "modelName": pick(raw, "model_name", "modelName", default=name),
        "version": pick(raw, "version", default=v),
        "stage": pick(raw, "stage"),
        "status": pick(raw, "status", default="completed"),
        **raw,
    }


@router.post("/ml/inference/run")
async def tm_inference_run(
    user: Annotated[User, Depends(RequireAdmin)],
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body = body or {}
    params = {
        "mode": body.get("mode", "full"),
        "publish": body.get("publish", False),
        "check_alerts": body.get("check_alerts", body.get("checkAlerts", True)),
        "pilot_cases": body.get("pilot_cases") or body.get("pilotCases") or ["nestos", "sandanski"],
    }
    for key in ("lstm_model_dir", "rf_model_dir", "dataset_dir"):
        if key in body:
            params[key] = body[key]
        camel = "".join(p.capitalize() if i else p for i, p in enumerate(key.split("_")))
        # lstmModelDir style
        parts = key.split("_")
        camel_key = parts[0] + "".join(p.title() for p in parts[1:])
        if camel_key in body:
            params[key] = body[camel_key]
    product = await ml_mod.run_inference(request=InferenceRunRequest(**params), _user=user)
    raw = dump(product)
    return {
        "runId": pick(raw, "run_id", "runId"),
        "mode": pick(raw, "mode"),
        "status": pick(raw, "status"),
        "startedAt": pick(raw, "started_at", "startedAt"),
        "finishedAt": pick(raw, "finished_at", "finishedAt"),
        "errors": pick(raw, "errors", default=[]),
        "warnings": pick(raw, "warnings", default=[]),
        **raw,
    }


@router.get("/ml/inference/status")
async def tm_inference_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await ml_mod.get_inference_status(_user=_user)
    raw = dump(product)
    models = {
        "lstm": bool(raw.get("lstm_model_available")),
        "randomForest": bool(raw.get("rf_model_available")),
    }
    aggregate = "ok" if any(models.values()) else "degraded"
    latest = raw.get("latest_run")
    if isinstance(latest, dict):
        latest = {
            "runId": pick(latest, "run_id", "runId"),
            "status": pick(latest, "status"),
            "finishedAt": pick(latest, "finished_at", "finishedAt"),
            **latest,
        }
    return {
        "status": aggregate,
        "modelsAvailable": models,
        "latestRun": latest,
        **raw,
    }


# ---------------------------------------------------------------------------
# Scenarios
# ---------------------------------------------------------------------------


@router.get("/scenarios/readiness")
async def tm_scenario_readiness(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await scenarios_mod.get_scenario_readiness(_user=_user)
    raw = dump(product)
    return {
        "ready": bool(raw.get("ready")),
        "checks": {
            "dataset": bool(raw.get("dataset_ready")),
            "lstm": bool(raw.get("lstm_ready")),
            "randomForest": bool(raw.get("random_forest_ready")),
        },
        "detail": raw.get("message"),
        **raw,
    }


@router.post("/scenarios/run")
async def tm_scenario_run(
    user: Annotated[User, Depends(RequireAuthenticated)],
    background_tasks: BackgroundTasks,
    body: dict[str, Any],
) -> dict[str, Any]:
    # Accept camelCase or snake_case.
    scenario = body.get("scenario") or {}
    if isinstance(scenario, dict):
        interventions = []
        for item in scenario.get("interventions") or []:
            if not isinstance(item, dict):
                continue
            remapped: dict[str, Any] = {
                "type": item.get("type"),
                "pilot_cases": item.get("pilot_cases") or item.get("pilotCases"),
                "params": item.get("params") or {},
            }
            geometry = item.get("geometry")
            if geometry is not None:
                remapped["geometry"] = geometry
            label = item.get("label")
            if label:
                remapped["label"] = label
            interventions.append(remapped)
        scenario_payload = {
            "name": scenario.get("name"),
            "description": scenario.get("description") or "",
            "interventions": interventions,
        }
    else:
        scenario_payload = scenario
    request_data = {
        "scenario": scenario_payload,
        "pilot_cases": body.get("pilot_cases") or body.get("pilotCases") or ["nestos", "sandanski"],
        "forecast_horizons_hours": body.get("forecast_horizons_hours")
        or body.get("forecastHorizonsHours")
        or [48, 72],
        "lstm_model_dir": body.get("lstm_model_dir") or body.get("lstmModelDir"),
        "rf_model_dir": body.get("rf_model_dir") or body.get("rfModelDir"),
        "dataset_dir": body.get("dataset_dir") or body.get("datasetDir"),
        "history_days": body.get("history_days") or body.get("historyDays") or 90,
    }
    request = ScenarioRunRequest.model_validate(request_data)
    product = await scenarios_mod.run_scenario(
        request=request,
        background_tasks=background_tasks,
        _user=user,
    )
    return to_tm_scenario_run(dump(product))


@router.get("/scenarios/runs")
async def tm_scenario_runs(
    user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    product = await scenarios_mod.list_scenario_run_history(_user=user, limit=limit)
    raw = dump(product)
    runs = raw.get("runs") or raw.get("items") or []
    items = [to_tm_scenario_run(dump(r) if not isinstance(r, dict) else r) for r in runs]
    return {"items": items}


@router.get("/scenarios/runs/{run_id}")
async def tm_scenario_run_detail(
    run_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await scenarios_mod.get_scenario_run_detail(run_id=run_id, _user=user)
    raw = dump(product)
    out = to_tm_scenario_run(raw)
    if "scenario_definition" in raw:
        out["scenarioDefinition"] = raw["scenario_definition"]
    return out


@router.post("/scenarios/compare")
async def tm_scenario_compare(
    user: Annotated[User, Depends(RequireAuthenticated)],
    body: dict[str, Any],
) -> dict[str, Any]:
    request = ScenarioCompareRequest.model_validate(
        {
            "baseline_run_id": body.get("baseline_run_id") or body.get("baselineRunId"),
            "scenario_run_ids": body.get("scenario_run_ids") or body.get("scenarioRunIds") or [],
        }
    )
    product = await scenarios_mod.compare_scenarios(request=request, _user=user)
    raw = dump(product)
    entries = []
    for entry in raw.get("entries") or []:
        if not isinstance(entry, dict):
            entry = dump(entry)
        entries.append(
            {
                "runId": pick(entry, "run_id", "runId"),
                "scenarioName": pick(entry, "scenario_name", "scenarioName"),
                "status": pick(entry, "status"),
                "summary": {
                    "avgDeltaPm25": pick(entry, "avg_delta_pm25"),
                    "avgDeltaNo2": pick(entry, "avg_delta_no2"),
                    "improvedCount": pick(entry, "improved_count"),
                    "worsenedCount": pick(entry, "worsened_count"),
                },
                **entry,
            }
        )
    return {
        "baselineRunId": pick(raw, "baseline_run_id", "baselineRunId"),
        "entries": entries,
        **raw,
    }


@router.get("/scenarios/runs/{run_id}/export")
async def tm_scenario_export(
    run_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    format: str = Query(default="json"),
) -> Any:
    fmt = format if format in {"csv", "json"} else "json"
    return await scenarios_mod.export_scenario_run(run_id=run_id, _user=user, format=fmt)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Governance / sharing
# ---------------------------------------------------------------------------


@router.get("/proposals")
async def tm_list_proposals(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
    status_filter: str | None = Query(default=None, alias="status"),
    source_type: str | None = Query(default=None),
    pilot_case: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    product = await proposals_mod.list_proposals_route(
        session=session,
        _user=user,
        status_filter=status_filter,
        source_type=source_type,
        pilot_case=pilot_case,
        limit=limit,
    )
    items = [to_tm_proposal(dump(p)) for p in product.proposals]
    return {"items": items, "total": len(items)}


@router.get("/proposals/{proposal_id}")
async def tm_get_proposal(
    proposal_id: str,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await proposals_mod.get_proposal_route(
        proposal_id=proposal_id,
        session=session,
        _user=user,
    )
    raw = dump(product)
    out = to_tm_proposal(raw)
    comments = []
    for comment in raw.get("comments") or []:
        if not isinstance(comment, dict):
            comment = dump(comment)
        comments.append(
            {
                "id": pick(comment, "comment_id", "id"),
                "body": pick(comment, "body"),
                "createdAt": pick(comment, "created_at", "createdAt"),
                **comment,
            }
        )
    out["comments"] = comments
    return out


@router.post("/proposals", status_code=status.HTTP_201_CREATED)
async def tm_create_proposal(
    body: dict[str, Any],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, Any]:
    request = CreateProposalRequest.model_validate(
        {
            "source_type": body.get("source_type") or body.get("sourceType") or "inference_alert",
            "source_id": body.get("source_id") or body.get("sourceId") or "manual",
            "pilot_case": body.get("pilot_case") or body.get("pilotCase") or "nestos",
            "title": body.get("title"),
            "summary": body.get("summary") or "",
            "source_payload": body.get("source_payload") or body.get("sourcePayload") or {},
            "transparency": body.get("transparency"),
        }
    )
    product = await proposals_mod.create_proposal_route(
        request=request,
        session=session,
        user=user,
    )
    return to_tm_proposal(dump(product))


@router.post("/proposals/{proposal_id}/decide")
async def tm_decide_proposal(
    proposal_id: str,
    body: dict[str, Any],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, Any]:
    request = DecideProposalRequest.model_validate(
        {
            "action": body.get("action"),
            "rationale": body.get("rationale") or "",
            "adapted_payload": body.get("adapted_payload") or body.get("adaptedPayload"),
        }
    )
    product = await proposals_mod.decide_proposal_route(
        proposal_id=proposal_id,
        request=request,
        session=session,
        user=user,
    )
    return to_tm_proposal(dump(product))


@router.get("/notifications")
async def tm_list_notifications(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    product = await proposals_mod.list_notifications_route(
        session=session,
        user=user,
        limit=limit,
    )
    raw = dump(product)
    notes = raw.get("notifications") or raw.get("items") or []
    items = []
    for note in notes:
        if not isinstance(note, dict):
            note = dump(note)
        items.append(
            {
                "id": note.get("notification_id") or note.get("id"),
                "title": note.get("title") or note.get("body") or "Notification",
                "read": bool(note.get("read") or note.get("is_read") or note.get("read_at")),
                "createdAt": note.get("created_at"),
                "href": None,
                **note,
            }
        )
    return {"items": items}


@router.get("/sharing/requests")
async def tm_sharing_requests(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    product = await sharing_mod.get_share_requests(
        user=user,
        session=session,
        status_filter=status_filter,
        limit=limit,
    )
    raw = dump(product)
    requests = raw.get("requests") or []
    items = [to_tm_share_request(dump(r) if not isinstance(r, dict) else r) for r in requests]
    return {"items": items, "total": raw.get("total", len(items))}


@router.post("/sharing/requests", status_code=status.HTTP_201_CREATED)
async def tm_sharing_create_request(
    body: dict[str, Any],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product_body = CreateShareRequestBody(
        dataset_id=body.get("datasetId") or body.get("dataset_id"),
        consumer_pilot=body.get("consumerPilot") or body.get("consumer_pilot"),
        purpose=body.get("purpose") or "cross-border-research",
    )
    product = await sharing_mod.post_share_request(
        body=product_body,
        user=user,
        session=session,
    )
    return to_tm_share_request(dump(product))


@router.post("/sharing/requests/{request_id}/decide")
async def tm_sharing_decide(
    request_id: str,
    body: dict[str, Any],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product_body = DecideShareRequestBody(
        action=body.get("action", "approve"),
        rationale=body.get("rationale"),
    )
    product = await sharing_mod.post_decide_share_request(
        request_id=request_id,
        body=product_body,
        user=user,
        session=session,
    )
    return to_tm_share_request(dump(product))


@router.get("/sharing/grants")
async def tm_sharing_grants(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
    dataset_id: str | None = None,
) -> dict[str, Any]:
    product = await sharing_mod.get_share_grants(
        user=user,
        session=session,
        dataset_id=dataset_id,
    )
    raw = dump(product)
    grants = raw.get("grants") or []
    items = [to_tm_share_grant(dump(g) if not isinstance(g, dict) else g) for g in grants]
    return {"items": items, "total": raw.get("total", len(items))}


@router.post("/sharing/grants/{grant_id}/revoke")
async def tm_sharing_revoke(
    grant_id: str,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    product_body = RevokeGrantBody(rationale=(body or {}).get("rationale"))
    product = await sharing_mod.post_revoke_grant(
        grant_id=grant_id,
        body=product_body,
        user=user,
        session=session,
    )
    return to_tm_share_grant(dump(product))


@router.get("/sharing/audit")
async def tm_sharing_audit(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
    request_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    product = await sharing_mod.get_share_audit(
        user=user,
        session=session,
        request_id=request_id,
        limit=limit,
    )
    raw = dump(product)
    events = raw.get("events") or raw.get("items") or []
    items = []
    for evt in events:
        if not isinstance(evt, dict):
            evt = dump(evt)
        items.append(
            {
                "id": evt.get("event_id") or evt.get("id"),
                "eventType": evt.get("event_type") or evt.get("eventType"),
                "requestId": evt.get("request_id"),
                "grantId": evt.get("grant_id"),
                "actorName": evt.get("actor_name") or evt.get("actor"),
                "createdAt": evt.get("created_at"),
                "payload": evt.get("payload") or {},
                **evt,
            }
        )
    return {"items": items}


# ---------------------------------------------------------------------------
# Catalog / map
# ---------------------------------------------------------------------------


@router.get("/catalog/datasets")
async def tm_catalog_datasets(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    q: str | None = None,
    theme: str | None = None,
    pilot_case: str | None = None,
    upstream_source: str | None = None,
) -> dict[str, Any]:
    # Pass format=None explicitly — calling the FastAPI route with default
    # Query(...) leaves a truthy Query object that filters every dataset out.
    product = await catalog_mod.list_all_datasets(
        user=user,
        session=session,
        q=q,
        theme=theme,
        format=None,
        pilot_case=pilot_case,
        upstream_source=upstream_source,
    )
    items = [to_tm_dataset(dump(ds)) for ds in product.items]
    return {"items": items, "total": product.total}


@router.get("/catalog/datasets/{dataset_id}")
async def tm_catalog_dataset(
    dataset_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    from catalog.dcat import AccessLevel, get_dataset
    from sharing.access import can_access_dataset

    dataset = get_dataset(dataset_id)
    if dataset is None or dataset.access_level == AccessLevel.CONFIDENTIAL:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset not found: {dataset_id}",
        )
    if dataset.access_level != AccessLevel.OPEN:
        decision = await can_access_dataset(session, user, dataset.id)
        if not decision.allowed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset not found: {dataset_id}",
            )
    return to_tm_dataset(dump(catalog_mod._serialize_dataset(dataset)))


@router.get("/map/layers")
async def tm_map_layers(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    group: str | None = None,
    pilot_region: str | None = None,
    kind: str | None = None,
) -> dict[str, Any]:
    product = await list_map_layers(group=group, pilot_region=pilot_region, kind=kind)
    items = [to_tm_map_layer(dict(layer)) for layer in (product.get("items") or [])]
    return {"items": items, "total": len(items), "layer_groups": product.get("layer_groups")}


@router.get("/map/layers/{layer_id}")
async def tm_map_layer_detail(
    layer_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    layer = get_map_layer(layer_id)
    if layer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Layer not found")
    return to_tm_map_layer(layer_to_dict(layer))


@router.get("/map/stations")
async def tm_map_stations(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    pilotCase: str | None = None,
    type: str | None = Query(default="AirQualityObserved,PointOfInterest"),
) -> dict[str, Any]:
    types = [t.strip() for t in (type or "").split(",") if t.strip()] or [
        "AirQualityObserved",
        "PointOfInterest",
    ]
    items: list[dict[str, Any]] = []
    for entity_type in types:
        try:
            entities = await broker_mod.list_entities(
                user=user,
                session=session,
                type=entity_type,
                id=None,
                attrs=None,
                q=None,
                limit=200,
                offset=None,
                geometry=None,
                georel=None,
                coordinates=None,
                geoproperty=None,
                timerel=None,
                timeAt=None,
                endTimeAt=None,
            )
        except HTTPException:
            continue
        for entity in entities:
            coords = coords_from_entity(entity)
            if coords is None:
                continue
            lon, lat = coords
            pilot = entity_pilot(entity)
            if pilotCase and pilot and pilot != pilotCase:
                continue
            items.append(
                {
                    "id": entity.get("id"),
                    "name": entity_name(entity),
                    "type": entity.get("type") or entity_type,
                    "lon": lon,
                    "lat": lat,
                    "pilotCase": pilot,
                }
            )
    return {"items": items}


@router.get("/map/heatmap")
async def tm_map_heatmap(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    metric: str = Query(...),
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    pilotCase: str | None = None,
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    try:
        entities = await broker_mod.list_entities(
            user=user,
            session=session,
            type="AirQualityObserved",
            id=None,
            attrs=None,
            q=None,
            limit=200,
            offset=None,
            geometry=None,
            georel=None,
            coordinates=None,
            geoproperty=None,
            timerel=None,
            timeAt=None,
            endTimeAt=None,
        )
    except HTTPException:
        entities = []
    for entity in entities:
        coords = coords_from_entity(entity)
        if coords is None:
            continue
        value = metric_from_entity(entity, metric)
        if value is None:
            continue
        pilot = entity_pilot(entity)
        if pilotCase and pilot and pilot != pilotCase:
            continue
        items.append({"lon": coords[0], "lat": coords[1], "value": value})
    return {
        "metric": metric,
        "from": from_,
        "to": to,
        "items": items,
    }


@router.get("/map/basemap")
async def tm_map_basemap(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    pilotCase: str | None = None,
) -> dict[str, Any]:
    region = next((r for r in PILOT_REGIONS if r.region_id == (pilotCase or "nestos")), PILOT_REGIONS[0])
    bbox = [region.bbox.west, region.bbox.south, region.bbox.east, region.bbox.north]
    center = [
        (region.bbox.west + region.bbox.east) / 2,
        (region.bbox.south + region.bbox.north) / 2,
    ]
    return {"center": center, "zoom": 11, "bbox": bbox}


# ---------------------------------------------------------------------------
# Privacy / me / compliance / audit
# ---------------------------------------------------------------------------


@router.get("/me")
async def tm_me(
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    return {
        "username": user.username or user.sub,
        "roles": sorted(user.roles),
        "pilotCases": list(allowed_pilot_cases(user)),
        "sub": user.sub,
        "email": user.email,
        "name": user.name,
    }


@router.get("/privacy/me/export")
async def tm_privacy_export(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    from db.gdpr import export_user_data

    data = await export_user_data(session, user.sub)
    return {
        "exportedAt": data.get("exported_at") or iso_now(),
        "subject": user.username or user.sub,
        "data": data,
    }


@router.post("/privacy/me/erasure-request", status_code=status.HTTP_202_ACCEPTED)
async def tm_privacy_erasure(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from app.routers.privacy import request_erasure
    from app.schemas.privacy import ErasureRequestBody

    rationale = (body or {}).get("rationale") or (body or {}).get("reason")
    product = await request_erasure(
        body=ErasureRequestBody(reason=rationale),
        user=user,
        session=session,
    )
    raw = dump(product)
    return {
        "accepted": True,
        "requestId": pick(raw, "request_id", "requestId"),
        "status": pick(raw, "status", default="queued"),
        **raw,
    }


@router.get("/compliance/ai-notice")
async def tm_ai_notice(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    from app.routers.compliance import get_ai_notice

    product = await get_ai_notice()
    raw = dump(product)
    return {
        "title": "AI system notice",
        "body": pick(raw, "disclaimer_en", "disclaimer", "body")
        or "Advisory outputs only; human review required.",
        "regulationRefs": pick(raw, "regulation_refs", "regulationRefs", default=["EU AI Act — limited risk"]),
        "updatedAt": "2026-01-01T00:00:00Z",
        **raw,
    }


@router.get("/admin/audit/access")
async def tm_admin_audit_access(
    user: Annotated[User, Depends(RequireAdmin)],
    session: AsyncSession = Depends(get_async_session),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    from app.routers.admin_audit import list_access_audit

    product = await list_access_audit(
        _admin=user,
        session=session,
        limit=limit,
        offset=offset,
    )
    raw = dump(product)
    items = []
    for evt in raw.get("items") or []:
        if not isinstance(evt, dict):
            evt = dump(evt)
        items.append(
            {
                "id": pick(evt, "event_id", "id"),
                "actor": pick(evt, "actor_sub_hash", "actor"),
                "action": pick(evt, "method", "action"),
                "resource": pick(evt, "path", "resource", "resource_id"),
                "createdAt": pick(evt, "created_at", "createdAt"),
                **evt,
            }
        )
    return {"items": items, "total": raw.get("total", len(items))}


# ---------------------------------------------------------------------------
# Sensitivity (capability: sensitivity) — before scenarios remount
# ---------------------------------------------------------------------------


@router.post("/sensitivity/run")
async def tm_sensitivity_run(
    user: Annotated[User, Depends(RequireAuthenticated)],
    body: dict[str, Any],
) -> dict[str, Any]:
    from app.schemas.scenarios import SensitivityStudyRequest

    mapped = tm_sensitivity_request_from_body(body or {})
    request = SensitivityStudyRequest(**mapped)
    product = await scenarios_mod.run_sensitivity_study_endpoint(
        request=request,
        _user=user,
    )
    return to_tm_sensitivity_run(dump(product))


@router.get("/sensitivity/runs")
async def tm_sensitivity_runs(
    user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    product = await scenarios_mod.list_sensitivity_study_history(
        _user=user,
        limit=limit,
    )
    raw = dump(product)
    studies = raw.get("studies") or raw.get("items") or []
    items = [
        to_tm_sensitivity_run(dump(s) if not isinstance(s, dict) else s)
        for s in studies
    ]
    return {"items": items, "total": len(items)}


@router.get("/sensitivity/runs/{run_id}")
async def tm_sensitivity_run_get(
    run_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await scenarios_mod.get_sensitivity_study_endpoint(
        study_id=run_id,
        _user=user,
    )
    return to_tm_sensitivity_run(dump(product))


@router.get("/sensitivity/runs/{run_id}/export")
async def tm_sensitivity_export(
    run_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await scenarios_mod.get_sensitivity_study_endpoint(
        study_id=run_id,
        _user=user,
    )
    data = dump(product)
    normalized = to_tm_sensitivity_run(data)
    return {
        "runId": normalized.get("runId") or run_id,
        "format": "json",
        "data": normalized,
    }


# ---------------------------------------------------------------------------
# Users (capability: users)
# ---------------------------------------------------------------------------


def _resolve_admin_realm(pilot_case: str | None) -> str:
    from auth.keycloak_admin import configured_realms

    realms = configured_realms()
    if pilot_case and pilot_case.strip():
        candidate = pilot_case.strip()
        if candidate in realms:
            return candidate
        # Still allow explicit realm names even if env list is stale.
        return candidate
    return realms[0]


def _keycloak_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, LookupError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    message = str(exc)
    if "already exists" in message.lower():
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail={"code": "keycloak_admin_error", "message": message},
    )


@router.get("/admin/users")
async def tm_admin_users_list(
    _user: Annotated[User, Depends(RequireAdmin)],
    pilotCase: str | None = Query(default=None),
) -> dict[str, Any]:
    from auth import keycloak_admin as kc

    try:
        token = kc.fetch_admin_token()
        if pilotCase:
            realm = _resolve_admin_realm(pilotCase)
            items = kc.list_managed_users(token, realm)
            # Extra filter by attribute when listing a realm that hosts multiple pilots.
            items = [
                u
                for u in items
                if not u.get("pilotCases") or pilotCase in (u.get("pilotCases") or [])
            ]
        else:
            items = []
            for realm in kc.configured_realms():
                items.extend(kc.list_managed_users(token, realm))
        return {"items": items, "total": len(items)}
    except Exception as exc:
        raise _keycloak_http_error(exc) from exc


@router.post("/admin/users", status_code=status.HTTP_201_CREATED)
async def tm_admin_users_create(
    _user: Annotated[User, Depends(RequireAdmin)],
    body: dict[str, Any],
) -> dict[str, Any]:
    from auth import keycloak_admin as kc

    username = (body or {}).get("username")
    pilot_cases = (body or {}).get("pilotCases") or (body or {}).get("pilot_cases") or []
    pilot = pilot_cases[0] if pilot_cases else None
    realm = _resolve_admin_realm(pilot)
    try:
        token = kc.fetch_admin_token()
        return kc.create_managed_user(
            token,
            realm,
            username=str(username or ""),
            email=(body or {}).get("email"),
            password=(body or {}).get("temporaryPassword")
            or (body or {}).get("temporary_password")
            or (body or {}).get("password"),
            roles=(body or {}).get("roles"),
            pilot_case=pilot or realm,
            enabled=bool((body or {}).get("enabled", True)),
            first_name=(body or {}).get("firstName") or (body or {}).get("first_name"),
            last_name=(body or {}).get("lastName") or (body or {}).get("last_name"),
        )
    except Exception as exc:
        raise _keycloak_http_error(exc) from exc


@router.get("/admin/users/{username}")
async def tm_admin_users_get(
    username: str,
    _user: Annotated[User, Depends(RequireAdmin)],
    pilotCase: str | None = Query(default=None),
) -> dict[str, Any]:
    from auth import keycloak_admin as kc

    try:
        token = kc.fetch_admin_token()
        realms = (
            [_resolve_admin_realm(pilotCase)]
            if pilotCase
            else kc.configured_realms()
        )
        last_error: Exception | None = None
        for realm in realms:
            try:
                return kc.get_managed_user_by_username(token, realm, username)
            except LookupError as exc:
                last_error = exc
                continue
        raise last_error or LookupError(f"User not found: {username}")
    except Exception as exc:
        raise _keycloak_http_error(exc) from exc


@router.patch("/admin/users/{username}")
async def tm_admin_users_patch(
    username: str,
    _user: Annotated[User, Depends(RequireAdmin)],
    body: dict[str, Any],
    pilotCase: str | None = Query(default=None),
) -> dict[str, Any]:
    from auth import keycloak_admin as kc

    try:
        token = kc.fetch_admin_token()
        realms = (
            [_resolve_admin_realm(pilotCase)]
            if pilotCase
            else kc.configured_realms()
        )
        found_realm: str | None = None
        user_id: str | None = None
        for realm in realms:
            existing = kc.find_user_by_username(token, realm, username)
            if existing and existing.get("id"):
                found_realm = realm
                user_id = str(existing["id"])
                break
        if not found_realm or not user_id:
            raise LookupError(f"User not found: {username}")

        pilot_cases = (body or {}).get("pilotCases")
        if pilot_cases is None:
            pilot_cases = (body or {}).get("pilot_cases")

        return kc.update_managed_user(
            token,
            found_realm,
            user_id,
            email=(body or {}).get("email"),
            enabled=(body or {}).get("enabled"),
            roles=(body or {}).get("roles"),
            pilot_cases=pilot_cases,
            first_name=(body or {}).get("firstName") or (body or {}).get("first_name"),
            last_name=(body or {}).get("lastName") or (body or {}).get("last_name"),
        )
    except Exception as exc:
        raise _keycloak_http_error(exc) from exc


@router.post("/admin/users/{username}/reset-password")
async def tm_admin_users_reset_password(
    username: str,
    _user: Annotated[User, Depends(RequireAdmin)],
    body: dict[str, Any] | None = None,
    pilotCase: str | None = Query(default=None),
) -> dict[str, Any]:
    from auth import keycloak_admin as kc
    import secrets as _secrets

    body = body or {}
    try:
        token = kc.fetch_admin_token()
        realms = (
            [_resolve_admin_realm(pilotCase)]
            if pilotCase
            else kc.configured_realms()
        )
        found_realm: str | None = None
        user_id: str | None = None
        for realm in realms:
            existing = kc.find_user_by_username(token, realm, username)
            if existing and existing.get("id"):
                found_realm = realm
                user_id = str(existing["id"])
                break
        if not found_realm or not user_id:
            raise LookupError(f"User not found: {username}")

        password = (
            body.get("temporaryPassword")
            or body.get("temporary_password")
            or body.get("password")
            or _secrets.token_urlsafe(12)
        )
        temporary = body.get("temporary")
        if temporary is None:
            temporary = True
        kc.reset_user_password(
            token,
            found_realm,
            user_id,
            str(password),
            temporary=bool(temporary),
        )
        return {"accepted": True}
    except Exception as exc:
        raise _keycloak_http_error(exc) from exc


# ---------------------------------------------------------------------------
# Files probe (capability check; must be registered before /files/{path})
# ---------------------------------------------------------------------------


@router.get("/files/_probe")
async def tm_files_probe(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    configured = garage_is_configured()
    return {
        "status": "ok" if configured else "degraded",
        "configured": configured,
    }


# ---------------------------------------------------------------------------
# Remount product routers for remaining management paths
# ---------------------------------------------------------------------------

# Scenarios live at /api/tm/scenarios (product remains /api/ml/scenarios).
router.include_router(scenarios_router)

# Remaining product surfaces under /api/tm with the same path suffixes.
router.include_router(platform_router)
router.include_router(sources_router)
router.include_router(pipelines_router)
router.include_router(broker_router)
router.include_router(ngsi_ld_router)
router.include_router(catalog_router)
router.include_router(map_router)
router.include_router(layers_router)
router.include_router(files_router)
router.include_router(alerts_router)
router.include_router(ml_router)
router.include_router(proposals_router)
router.include_router(sharing_router)
router.include_router(me_router)
router.include_router(privacy_router)
router.include_router(compliance_router)
router.include_router(admin_audit_router)
