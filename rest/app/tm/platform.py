"""Platform status, overview, options, analytics, and reports."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field

from adapter import TmContext, TwinError
from broker.historization import count_observations_by_entity_type
from broker.service import broker_is_configured, ping_broker
from map.facility_alerts import DEFAULT_ALERT_MAX_AGE_HOURS, fetch_active_alerts
from pipelines.run import list_graph_names
from sources.pilot_regions import PILOT_REGIONS
from sources.registry import external_api_sources

from app.data_health import build_platform_data_health
from app.municipal_reports import generate_municipal_report, list_municipal_reports
from app.platform_analytics import (
    ANALYTICS_WINDOW_DAYS,
    DEFAULT_ANALYTICS_WINDOW_DAYS,
    build_platform_analytics,
    resolve_analytics_window_days,
)
from app.platform_health import check_platform_dependencies
from app.platform_overview import build_platform_overview
from app.routers import platform as platform_mod
from app.tm.alerts import _ALERT_STATE
from app.tm.deps import query_int, query_opt_int, query_str, require_user, tm_session
from app.tm_normalize import (
    alert_id_from_raw,
    dump,
    iso_now,
    map_overall_status,
    to_tm_analytics_components,
)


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


async def _broker_status() -> str:
    if not broker_is_configured():
        return "degraded"
    try:
        await ping_broker()
        return "ok"
    except Exception:
        return "error"


class TmReportGenerateBody(BaseModel):
    type: str | None = None
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
    pilot_case: str | None = None

    model_config = {"populate_by_name": True}


class Platform:
    async def status(self, ctx: TmContext) -> dict[str, Any]:
        require_user(ctx)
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

    async def overview(self, ctx: TmContext) -> dict[str, Any]:
        require_user(ctx)
        async with tm_session() as session:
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
                records = await fetch_active_alerts(
                    session, max_age_hours=DEFAULT_ALERT_MAX_AGE_HOURS
                )
                alert_total = len(
                    [
                        r
                        for r in records
                        if alert_id_from_raw(r) not in _ALERT_STATE
                        or not _ALERT_STATE[alert_id_from_raw(r)].get("dismissedAt")
                    ]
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

    async def data_health(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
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

    async def options(self, ctx: TmContext) -> dict[str, Any]:
        require_user(ctx)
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
                {"id": "delta_pm10_pct", "label": "Δ PM10 (%)"},
                {"id": "delta_o3_pct", "label": "Δ O₃ (%)"},
                {"id": "delta_pm25", "label": "Δ PM2.5 (absolute)"},
                {"id": "delta_no2", "label": "Δ NO₂ (absolute)"},
                {"id": "delta_pm10", "label": "Δ PM10 (absolute)"},
                {"id": "delta_o3", "label": "Δ O₃ (absolute)"},
                {"id": "pm25", "label": "PM2.5 (alias → Δ %)"},
                {"id": "no2", "label": "NO₂ (alias → Δ %)"},
                {"id": "pm10", "label": "PM10 (alias → Δ %)"},
                {"id": "o3", "label": "O₃ (alias → Δ %)"},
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

    async def analytics(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        days = query_opt_int(ctx, "days")
        from_ = query_str(ctx, "from")
        to = query_str(ctx, "to")
        try:
            window_days = _resolve_tm_analytics_days(days, from_, to)
        except ValueError as exc:
            raise TwinError(422, "invalid_query", str(exc)) from exc
        async with tm_session() as session:
            analytics = await build_platform_analytics(session, user, days=window_days)
        raw = dump(analytics)
        return {
            "components": to_tm_analytics_components(raw),
            "updatedAt": iso_now(),
        }

    async def reports(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        pilot_case = query_str(ctx, "pilot_case")
        limit = query_int(ctx, "limit", 20, ge=1, le=100)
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
                    "href": f"/api/tm/files/{raw.get('storage_key')}"
                    if raw.get("storage_key")
                    else None,
                    **raw,
                }
            )
        return {"items": items}

    async def generate_report(self, ctx: TmContext) -> dict[str, Any]:
        from auth.pilot_scope import can_export_reports

        user = require_user(ctx)
        if not can_export_reports(user):
            raise TwinError(403, "forbidden", "Report generation not permitted")
        body = TmReportGenerateBody.model_validate(ctx.body or {})
        pilot = body.pilot_case or query_str(ctx, "pilot_case")
        try:
            async with tm_session() as session:
                entry = await generate_municipal_report(session, user, pilot_case=pilot)
        except PermissionError as exc:
            raise TwinError(403, "forbidden", str(exc)) from exc
        raw = dump(entry)
        return {
            "accepted": True,
            "reportId": raw.get("report_id"),
            "status": "ready",
            **raw,
        }
