"""Twin Manager v1 management surface under ``/api/tm/…``.

Thin adapters over the same services/handlers used by product ``/api/…`` routes.
Product response shapes stay unchanged; management routes return normative v1
envelopes (see twin-manager ``docs/contract/v1.md``).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from broker.historization import count_observations_by_entity_type
from files.service import garage_is_configured
from map.facility_alerts import DEFAULT_ALERT_MAX_AGE_HOURS, fetch_active_alerts
from pipelines.run import list_graph_names
from sources.health import check_source
from sources.registry import external_api_sources, get_reference, list_references

from app.data_health import build_platform_data_health
from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAdmin, RequireAuthenticated
from app.municipal_reports import generate_municipal_report, list_municipal_reports
from app.platform_analytics import build_platform_analytics
from app.platform_health import check_platform_dependencies
from app.platform_overview import build_platform_overview
from app.routers import alerts as alerts_mod
from app.routers import broker as broker_mod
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
from app.routers.auth import twin_manager_login
from app.routers.broker import router as broker_router
from app.routers.catalog import router as catalog_router
from app.routers.compliance import router as compliance_router
from app.routers.files import router as files_router
from app.routers.layers import router as layers_router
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
from app.schemas.auth import TwinLoginRequest, TwinLoginResponse

router = APIRouter(tags=["twin-manager"])


def _dump(model: Any) -> Any:
    if hasattr(model, "model_dump"):
        return model.model_dump(mode="json")
    return model


def _map_overall_status(value: str | None) -> str:
    if value in {"ok", "healthy", "up", "success"}:
        return "ok"
    if value in {"degraded", "warn", "warning"}:
        return "degraded"
    if value in {"error", "unhealthy", "critical", "down", "fail", "failed"}:
        return "error"
    return "degraded"


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


@router.post("/auth/login", response_model=TwinLoginResponse, summary="Twin Manager password login")
def tm_login(body: TwinLoginRequest) -> TwinLoginResponse:
    return twin_manager_login(body)


# ---------------------------------------------------------------------------
# Platform
# ---------------------------------------------------------------------------


@router.get("/platform/status")
async def tm_platform_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    status_map = await check_platform_dependencies()
    dataspace = status_map.get("dataspace")
    ds = dataspace if isinstance(dataspace, dict) else {}
    aggregate = _map_overall_status(str(ds.get("status") or "ok"))
    return {
        "status": aggregate,
        "dataspace": ds,
        "broker": {"status": "ok"},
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
        alert_total = len(records)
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
        "updatedAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }


@router.get("/platform/data-health")
async def tm_platform_data_health(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    report = await build_platform_data_health(session, user)
    product = platform_mod._data_health_response(report)
    payload = _dump(product)
    feeds = [
        {
            "id": check["id"],
            "label": check["label"],
            "status": _map_overall_status(check.get("status")),
            "detail": check.get("detail"),
        }
        for check in payload.get("checks") or []
    ]
    return {
        "status": _map_overall_status(payload.get("overall")),
        "feeds": feeds,
        "historization": {"status": "ok"},
        "pipelines": {
            "status": _map_overall_status(payload.get("overall")),
        },
        # Product fields retained as extras for richer Twin Manager clients.
        "overall": payload.get("overall"),
        "checked_at": payload.get("checked_at"),
        "checks": payload.get("checks"),
        "pilots": payload.get("pilots"),
        "scenario_ready": payload.get("scenario_ready"),
        "summary": payload.get("summary"),
    }


@router.get("/platform/analytics")
async def tm_platform_analytics(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    analytics = await build_platform_analytics(session, user)
    raw = _dump(analytics)
    series: list[dict[str, Any]] = []
    for key, label in (
        ("observations_by_day", "Observations by day"),
        ("historized_by_entity_type", "Historized by entity type"),
        ("live_by_entity_type", "Live entities by type"),
    ):
        points_raw = raw.get(key) or []
        if not isinstance(points_raw, list):
            continue
        points = []
        for p in points_raw:
            if not isinstance(p, dict):
                continue
            t = p.get("category") or p.get("name") or p.get("t")
            v = p.get("value") if "value" in p else p.get("v")
            if t is None or v is None:
                continue
            points.append({"t": str(t), "v": v})
        series.append({"id": key, "label": label, "points": points})
    return {
        "series": series,
        "updatedAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        **raw,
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
        raw = _dump(entry)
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
    raw = _dump(entry)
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
        raw = _dump(src)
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
    return {"items": [_dump(ref) for ref in refs]}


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
        "checkedAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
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
    return {"items": [_dump(g) for g in product.graphs]}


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
        # Best-effort: treat named graph as a backfill source hint when product supports it.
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
    raw = _dump(result)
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
    raw = _dump(result)
    return {"accepted": True, "graph": graph_name, **raw}


# ---------------------------------------------------------------------------
# NGSI-LD list envelope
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
    raw = _dump(product)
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
    raw = _dump(product)
    return {
        "registered": raw.get("registered", 0),
        "callbackUrl": raw.get("callback_url") or raw.get("callbackUrl"),
        **raw,
    }


# ---------------------------------------------------------------------------
# Alerts / ML / governance / sharing list envelopes
# ---------------------------------------------------------------------------


@router.get("/alerts/active")
async def tm_alerts_active(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    max_age_hours: int = Query(DEFAULT_ALERT_MAX_AGE_HOURS, ge=1, le=168),
) -> dict[str, Any]:
    product = await alerts_mod.list_active_alerts(
        user=user,
        session=session,
        max_age_hours=max_age_hours,
    )
    items = []
    for alert in product.items:
        raw = _dump(alert)
        severity = str(raw.get("risk_level") or "warning").lower()
        if severity in {"high", "critical"}:
            severity = "critical"
        elif severity in {"medium", "moderate", "warning"}:
            severity = "warning"
        else:
            severity = "info"
        title = f"{raw.get('pollutant', 'Alert')} ({raw.get('risk_level', 'alert')})"
        items.append(
            {
                "id": raw.get("entity_id") or f"{raw.get('pilot_case')}-{raw.get('pollutant')}",
                "severity": severity,
                "title": title,
                "entityId": raw.get("entity_id"),
                "startedAt": raw.get("observed_at"),
                "pilotCase": raw.get("pilot_case"),
                **raw,
            }
        )
    return {"items": items, "total": product.total}


@router.get("/ml/jobs")
async def tm_ml_jobs(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await ml_mod.list_ml_jobs(_user=_user)
    return {"items": [_dump(job) for job in product.jobs]}


@router.get("/ml/inference/status")
async def tm_inference_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await ml_mod.get_inference_status(_user=_user)
    raw = _dump(product)
    models = {
        "lstm": bool(raw.get("lstm_model_available")),
        "randomForest": bool(raw.get("rf_model_available")),
    }
    aggregate = "ok" if any(models.values()) else "degraded"
    latest = raw.get("latest_run")
    return {
        "status": aggregate,
        "modelsAvailable": models,
        "latestRun": latest,
        **raw,
    }


@router.get("/scenarios/readiness")
async def tm_scenario_readiness(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    product = await scenarios_mod.get_scenario_readiness(_user=_user)
    raw = _dump(product)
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
    items = []
    for proposal in product.proposals:
        raw = _dump(proposal)
        items.append(
            {
                "id": raw.get("proposal_id") or raw.get("id"),
                "title": raw.get("title"),
                "status": raw.get("status"),
                "createdAt": raw.get("created_at"),
                **raw,
            }
        )
    return {"items": items, "total": len(items)}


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
    raw = _dump(product)
    notes = raw.get("notifications") or raw.get("items") or []
    items = []
    for note in notes:
        if not isinstance(note, dict):
            note = _dump(note)
        items.append(
            {
                "id": note.get("notification_id") or note.get("id"),
                "title": note.get("title") or note.get("body") or "Notification",
                "read": bool(note.get("read") or note.get("is_read")),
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
    raw = _dump(product)
    requests = raw.get("requests") or []
    items = []
    for req in requests:
        if not isinstance(req, dict):
            req = _dump(req)
        items.append(
            {
                "id": req.get("request_id") or req.get("id"),
                "datasetId": req.get("dataset_id"),
                "providerPilot": req.get("provider_pilot"),
                "consumerPilot": req.get("consumer_pilot"),
                "purpose": req.get("purpose"),
                "status": req.get("status"),
                "createdAt": req.get("created_at"),
                "updatedAt": req.get("updated_at"),
                **req,
            }
        )
    return {"items": items, "total": raw.get("total", len(items))}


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
    raw = _dump(product)
    grants = raw.get("grants") or []
    items = []
    for grant in grants:
        if not isinstance(grant, dict):
            grant = _dump(grant)
        items.append(
            {
                "id": grant.get("grant_id") or grant.get("id"),
                "requestId": grant.get("request_id"),
                "datasetId": grant.get("dataset_id"),
                "providerPilot": grant.get("provider_pilot"),
                "consumerPilot": grant.get("consumer_pilot"),
                "expiresAt": grant.get("expires_at"),
                "revokedAt": grant.get("revoked_at"),
                "createdAt": grant.get("created_at"),
                **grant,
            }
        )
    return {"items": items, "total": raw.get("total", len(items))}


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
    raw = _dump(product)
    events = raw.get("events") or raw.get("items") or []
    items = []
    for evt in events:
        if not isinstance(evt, dict):
            evt = _dump(evt)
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
