"""CamelCase / items-envelope helpers for Twin Manager v2 adapters."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any


def dump(model: Any) -> Any:
    if isinstance(model, dict):
        return model
    model_dump = getattr(model, "model_dump", None)
    if callable(model_dump):
        try:
            return model_dump(mode="json")
        except TypeError:
            return model_dump()
    return model


def iso_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _maybe_iso(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat().replace("+00:00", "Z")
    return value


def to_tm_analytics_components(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Map product analytics aggregates to twin-manager.v2 page components."""
    components: list[dict[str, Any]] = []
    summary = raw.get("summary")
    if isinstance(summary, dict):
        for key, title in (
            ("live_entities", "Live entities"),
            ("total_historized_observations", "Historized observations"),
            ("total_layers", "Raster layers"),
        ):
            value = summary.get(key)
            if value is None:
                continue
            components.append(
                {
                    "id": key,
                    "type": "kpi",
                    "title": title,
                    "data": [{"value": value}],
                    "encoding": {"value": "value"},
                }
            )

    for key, chart_type, title in (
        ("observations_by_day", "line", "Observations by day"),
        ("historized_by_entity_type", "bar", "Historized by entity type"),
        ("live_by_entity_type", "bar", "Live entities by type"),
    ):
        points_raw = raw.get(key) or []
        if not isinstance(points_raw, list):
            continue
        data: list[dict[str, Any]] = []
        for point in points_raw:
            if not isinstance(point, dict):
                continue
            t = point.get("category") or point.get("name") or point.get("t")
            v = point.get("value") if "value" in point else point.get("v")
            if t is None or v is None:
                continue
            data.append({"t": str(t), "v": v})
        components.append(
            {
                "id": key,
                "type": chart_type,
                "title": title,
                "data": data,
                "encoding": {"x": "t", "y": "v"},
            }
        )
    return components


def map_overall_status(value: str | None) -> str:
    if value in {"ok", "healthy", "up", "success", "completed", "passed"}:
        return "ok"
    if value in {"degraded", "warn", "warning", "pending", "queued"}:
        return "degraded"
    if value in {"error", "unhealthy", "critical", "down", "fail", "failed"}:
        return "error"
    return "degraded"


def pick(raw: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in raw and raw[key] is not None:
            return raw[key]
    return default


def alert_id_from_raw(raw: dict[str, Any]) -> str:
    return str(
        pick(raw, "entity_id", "entityId", "id")
        or f"{pick(raw, 'pilot_case', 'pilotCase')}-{pick(raw, 'pollutant')}"
    )


def to_tm_alert(raw: dict[str, Any], *, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    severity = str(pick(raw, "risk_level", "severity", "riskLevel") or "warning").lower()
    if severity in {"high", "critical"}:
        severity = "critical"
    elif severity in {"medium", "moderate", "warning"}:
        severity = "warning"
    else:
        severity = "info"
    title = pick(raw, "title") or (
        f"{pick(raw, 'pollutant', default='Alert')} ({pick(raw, 'risk_level', default='alert')})"
    )
    item = {
        "id": alert_id_from_raw(raw),
        "severity": severity,
        "title": title,
        "entityId": pick(raw, "entity_id", "entityId"),
        "startedAt": pick(raw, "observed_at", "startedAt", "started_at"),
        "pilotCase": pick(raw, "pilot_case", "pilotCase"),
        **raw,
    }
    if overrides:
        item.update(overrides)
    return item


def to_tm_proposal(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": pick(raw, "proposal_id", "id"),
        "title": pick(raw, "title"),
        "summary": pick(raw, "summary"),
        "status": pick(raw, "status"),
        "sourceType": pick(raw, "source_type", "sourceType"),
        "sourceId": pick(raw, "source_id", "sourceId"),
        "pilotCase": pick(raw, "pilot_case", "pilotCase"),
        "createdAt": pick(raw, "created_at", "createdAt"),
        "updatedAt": pick(raw, "updated_at", "updatedAt"),
        "decidedAt": pick(raw, "decided_at", "decidedAt"),
        "decisionRationale": pick(raw, "decision_rationale", "decisionRationale"),
        **raw,
    }


def to_tm_share_request(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": pick(raw, "request_id", "id"),
        "datasetId": pick(raw, "dataset_id", "datasetId"),
        "providerPilot": pick(raw, "provider_pilot", "providerPilot"),
        "consumerPilot": pick(raw, "consumer_pilot", "consumerPilot"),
        "purpose": pick(raw, "purpose"),
        "status": pick(raw, "status"),
        "createdAt": pick(raw, "created_at", "createdAt"),
        "updatedAt": pick(raw, "updated_at", "updatedAt"),
        **raw,
    }


def to_tm_share_grant(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": pick(raw, "grant_id", "id"),
        "requestId": pick(raw, "request_id", "requestId"),
        "datasetId": pick(raw, "dataset_id", "datasetId"),
        "providerPilot": pick(raw, "provider_pilot", "providerPilot"),
        "consumerPilot": pick(raw, "consumer_pilot", "consumerPilot"),
        "expiresAt": pick(raw, "expires_at", "expiresAt"),
        "revokedAt": pick(raw, "revoked_at", "revokedAt"),
        "createdAt": pick(raw, "created_at", "createdAt"),
        **raw,
    }


def to_tm_scenario_run(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "runId": pick(raw, "run_id", "runId"),
        "scenarioName": pick(raw, "scenario_name", "scenarioName"),
        "status": pick(raw, "status"),
        "startedAt": pick(raw, "started_at", "startedAt"),
        "finishedAt": pick(raw, "finished_at", "finishedAt"),
        "errors": pick(raw, "errors", default=[]),
        "warnings": pick(raw, "warnings", default=[]),
        "impacts": pick(raw, "impacts", default=[]),
        **raw,
    }


def to_tm_observation(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(pick(raw, "id")),
        "entityId": pick(raw, "entity_id", "entityId"),
        "entityType": pick(raw, "entity_type", "entityType"),
        "observedAt": pick(raw, "observed_at", "observedAt"),
        "source": pick(raw, "source"),
        "payload": pick(raw, "payload", default={}),
        **raw,
    }


def to_tm_dataset(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": pick(raw, "id"),
        "title": pick(raw, "title", "name"),
        "description": pick(raw, "description"),
        "accessLevel": pick(raw, "access_level", "accessLevel"),
        "keywords": pick(raw, "themes", "keywords", default=[]),
        **raw,
    }


def coords_from_entity(entity: dict[str, Any]) -> tuple[float, float] | None:
    location = entity.get("location") or {}
    value = location.get("value") if isinstance(location, dict) else None
    if not isinstance(value, dict):
        from broker.ngsi_attrs import ngsi_property_value

        value = ngsi_property_value(entity, "location")
    if isinstance(value, dict):
        coords = value.get("coordinates")
        if isinstance(coords, list) and len(coords) >= 2:
            try:
                return float(coords[0]), float(coords[1])
            except (TypeError, ValueError):
                return None
    return None


def entity_name(entity: dict[str, Any]) -> str:
    for key in ("name", "stationName", "label"):
        attr = entity.get(key)
        if isinstance(attr, dict) and attr.get("value") is not None:
            return str(attr["value"])
        if isinstance(attr, str) and attr.strip():
            return attr
    return str(entity.get("id") or "unknown")


def entity_pilot(entity: dict[str, Any]) -> str | None:
    from broker.ngsi_attrs import infer_pilot_case

    return infer_pilot_case(entity)


def metric_from_entity(entity: dict[str, Any], metric: str) -> float | None:
    from broker.ngsi_attrs import ngsi_property_value

    aliases = {
        "pm25": ("pm25", "PM25", "pm2p5"),
        "pm10": ("pm10", "PM10"),
        "no2": ("no2", "NO2"),
        "o3": ("o3", "O3"),
        "so2": ("so2", "SO2"),
    }
    keys = aliases.get(metric.lower(), (metric,))
    for key in keys:
        value = ngsi_property_value(entity, key)
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def tm_map_kind(kind: str | None) -> str | None:
    if not kind:
        return None
    lowered = str(kind).lower()
    if "raster" in lowered or "cog" in lowered or "tile" in lowered:
        return "raster" if "tile" not in lowered else "tile"
    if "vector" in lowered:
        return "vector"
    return kind


def tm_layer_style_hints(raw: dict[str, Any]) -> dict[str, Any] | None:
    hints: dict[str, Any] = {}
    layer_id = str(raw.get("id") or "")
    entity_type = None
    filt = raw.get("filter")
    if isinstance(filt, dict):
        entity_type = filt.get("entity_type")
    if layer_id == "aq_observations" or entity_type == "AirQualityObserved":
        hints["metricProperty"] = "pm25"
        hints["heatmap"] = True
    elif layer_id == "poi_vulnerability" or entity_type == "PointOfInterest":
        hints["metricProperty"] = "vulnerability_score"
        hints["heatmap"] = False
    indicator = raw.get("indicator")
    if indicator and "metricProperty" not in hints:
        hints["metricProperty"] = str(indicator)
    return hints or None


def tm_layer_default_enabled(raw: dict[str, Any]) -> bool:
    layer_id = str(raw.get("id") or "")
    return layer_id in {"aq_observations", "poi_vulnerability"}


def tm_layer_bbox(raw: dict[str, Any]) -> list[float] | None:
    from sources.pilot_regions import PILOT_REGIONS

    pilot = raw.get("pilot_region") or raw.get("pilotCase")
    if not pilot:
        return None
    for region in PILOT_REGIONS:
        if region.region_id == pilot:
            return [
                region.bbox.west,
                region.bbox.south,
                region.bbox.east,
                region.bbox.north,
            ]
    return None


def to_tm_map_layer(raw: dict[str, Any]) -> dict[str, Any]:
    kind = tm_map_kind(raw.get("kind"))
    geometry = raw.get("geometry")
    href = raw.get("geojson_url") or raw.get("tiles_url_template") or raw.get("href")
    tile_template = raw.get("tiles_url_template") or raw.get("tileUrlTemplate")
    style_hints = tm_layer_style_hints(raw)
    item = {
        "id": raw.get("id"),
        "name": raw.get("title") or raw.get("name") or raw.get("id"),
        "kind": kind,
        "geometry": geometry,
        "group": raw.get("group"),
        "defaultEnabled": tm_layer_default_enabled(raw),
        "pilotCase": raw.get("pilot_region") or raw.get("pilotCase"),
        "href": href,
        "tileUrlTemplate": tile_template,
        "bbox": tm_layer_bbox(raw),
        "style": raw.get("style"),
        "styleHints": style_hints,
        "legend": raw.get("legend"),
        **raw,
    }
    # Prefer contract field names when both exist.
    item["kind"] = kind
    item["name"] = raw.get("title") or raw.get("name") or raw.get("id")
    item["pilotCase"] = raw.get("pilot_region") or raw.get("pilotCase")
    item["defaultEnabled"] = tm_layer_default_enabled(raw)
    if style_hints is not None:
        item["styleHints"] = style_hints
    bbox = tm_layer_bbox(raw)
    if bbox is not None:
        item["bbox"] = bbox
    return item


# ---------------------------------------------------------------------------
# Sensitivity (twin-manager.v2 / v1 §5.10)
# ---------------------------------------------------------------------------

_SENSITIVITY_PARAM_ALIASES: dict[str, tuple[str, str]] = {
    "traffic_cut": ("traffic_reduction", "percent"),
    "traffic_reduction": ("traffic_reduction", "percent"),
    "greening": ("greening", "percent"),
    "industrial_cut": ("industrial_reduction", "percent"),
    "industrial_reduction": ("industrial_reduction", "percent"),
    "ndvi": ("greening", "ndvi_delta"),
}


def _map_sensitivity_status(value: str | None) -> str:
    if value in {"ok", "success", "completed", "passed"}:
        return "ok"
    if value in {"error", "failed", "fail"}:
        return "error"
    if value in {"running", "queued", "pending"}:
        return value if value == "running" else "queued"
    if value == "partial":
        return "degraded"
    return value or "degraded"


def resolve_sensitivity_lever(param_id: str) -> tuple[str, str]:
    """Map a contract parameter id to (intervention_type, param_key)."""
    key = (param_id or "").strip()
    if key in _SENSITIVITY_PARAM_ALIASES:
        return _SENSITIVITY_PARAM_ALIASES[key]
    if "." in key:
        intervention_type, param_key = key.split(".", 1)
        return intervention_type, param_key
    return key, "percent"


def tm_sensitivity_request_from_body(body: dict[str, Any]) -> dict[str, Any]:
    """Convert twin-manager POST /sensitivity/run body to product SensitivityStudyRequest fields."""
    method = body.get("method") or "oat"
    methods = body.get("methods")
    if not methods:
        methods = [method] if isinstance(method, str) else ["oat"]

    parameters: list[dict[str, Any]] = []
    baselines: list[float] = []
    for item in body.get("parameters") or []:
        if not isinstance(item, dict):
            continue
        param_id = str(item.get("id") or item.get("parameterId") or "")
        intervention_type, param_key = resolve_sensitivity_lever(param_id)
        if item.get("intervention_type") or item.get("interventionType"):
            intervention_type = str(
                item.get("intervention_type") or item.get("interventionType")
            )
        if item.get("param_key") or item.get("paramKey"):
            param_key = str(item.get("param_key") or item.get("paramKey"))
        low = item.get("low")
        high = item.get("high")
        bounds = item.get("bounds")
        if bounds is None and low is not None and high is not None:
            bounds = [float(low), float(high)]
        spec: dict[str, Any] = {
            "intervention_type": intervention_type,
            "param_key": param_key,
        }
        if bounds is not None:
            spec["bounds"] = bounds
        parameters.append(spec)
        if item.get("baseline") is not None:
            baselines.append(float(item["baseline"]))

    output_metrics = body.get("outputMetrics") or body.get("output_metrics") or []
    output_metric = body.get("output_metric") or body.get("outputMetric")
    if not output_metric and output_metrics:
        output_metric = output_metrics[0]
    if not output_metric:
        output_metric = "delta_pm25_pct"
    else:
        from ml.sensitivity.problem import normalize_output_metric

        output_metric = normalize_output_metric(str(output_metric))

    reference = body.get("reference_percent")
    if reference is None:
        reference = body.get("referencePercent")
    if reference is None and baselines:
        reference = baselines[0]
    if reference is None:
        reference = 20.0

    pilot_cases = (
        body.get("pilotCases")
        or body.get("pilot_cases")
        or ["nestos", "sandanski"]
    )

    return {
        "name": body.get("name") or "Sensitivity study",
        "parameters": parameters,
        "methods": list(methods),
        "output_metric": str(output_metric),
        "reference_percent": float(reference),
        "pilot_cases": list(pilot_cases),
        "oat_steps": int(body.get("oat_steps") or body.get("oatSteps") or 11),
        "sobol_samples": int(body.get("sobol_samples") or body.get("sobolSamples") or 64),
        "ranking_method": body.get("ranking_method")
        or body.get("rankingMethod")
        or "combined",
    }


def to_tm_sensitivity_run(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a product sensitivity study to twin-manager contract shape."""
    methods = pick(raw, "methods", default=[]) or []
    method = methods[0] if methods else pick(raw, "method", default="oat")

    rankings_out: list[dict[str, Any]] = []
    for row in pick(raw, "rankings", default=[]) or []:
        if not isinstance(row, dict):
            row = dump(row)
        rankings_out.append(
            {
                "parameterId": pick(row, "factor_id", "parameterId", "parameter"),
                "score": pick(row, "score"),
                **row,
            }
        )

    sobol_indices: list[dict[str, Any]] = []
    sobol = pick(raw, "sobol_result", "sobolResult", "sobolIndices")
    if isinstance(sobol, dict) and "first_order" in sobol:
        first_order = sobol.get("first_order") or {}
        total_order = sobol.get("total_order") or {}
        params = sobol.get("parameters") or list(first_order.keys())
        for name in params:
            sobol_indices.append(
                {
                    "parameterId": name,
                    "S1": first_order.get(name),
                    "ST": total_order.get(name),
                }
            )
    elif isinstance(sobol, list):
        sobol_indices = list(sobol)

    summary = pick(raw, "summary", "decisionBrief")
    decision_brief = None
    if isinstance(summary, dict):
        bullets = pick(summary, "bullets", "recommendations", default=[]) or []
        decision_brief = {
            "title": pick(summary, "headline", "title") or "",
            "summary": pick(summary, "summary")
            or (" ".join(str(b) for b in bullets) if bullets else ""),
            "recommendations": list(bullets),
            **summary,
        }

    started = pick(raw, "started_at", "startedAt")
    finished = pick(raw, "finished_at", "finishedAt")
    if hasattr(started, "isoformat"):
        started = started.isoformat().replace("+00:00", "Z")
    if hasattr(finished, "isoformat"):
        finished = finished.isoformat().replace("+00:00", "Z")

    return {
        **raw,
        "runId": pick(raw, "study_id", "runId", "id"),
        "method": method,
        "status": _map_sensitivity_status(str(pick(raw, "status") or "")),
        "startedAt": started,
        "finishedAt": finished,
        "rankings": rankings_out,
        "sobolIndices": sobol_indices,
        "decisionBrief": decision_brief,
    }


def to_tm_job(raw: dict[str, Any], *, detail: bool = False) -> dict[str, Any]:
    """Map product job item/detail (snake_case) to TM camelCase."""
    scheduled = pick(raw, "scheduled_at", "scheduledAt")
    if hasattr(scheduled, "isoformat"):
        scheduled = scheduled.isoformat().replace("+00:00", "Z")
    item: dict[str, Any] = {
        "id": pick(raw, "id"),
        "status": pick(raw, "status") or "",
        "taskName": pick(raw, "task_name", "taskName") or "",
        "queue": pick(raw, "queue") or "default",
        "priority": int(pick(raw, "priority") or 0),
        "attempts": int(pick(raw, "attempts") or 0),
        "scheduledAt": scheduled,
        "queuedAt": _maybe_iso(pick(raw, "queued_at", "queuedAt")),
        "startedAt": _maybe_iso(pick(raw, "started_at", "startedAt")),
        "finishedAt": _maybe_iso(pick(raw, "finished_at", "finishedAt")),
        "durationSeconds": pick(raw, "duration_seconds", "durationSeconds"),
        "abortRequested": bool(pick(raw, "abort_requested", "abortRequested") or False),
        "args": pick(raw, "args") or {},
        "lock": pick(raw, "lock"),
        "queueingLock": pick(raw, "queueing_lock", "queueingLock"),
    }
    if detail or "result_available" in raw or "resultAvailable" in raw:
        item["resultAvailable"] = bool(
            pick(raw, "result_available", "resultAvailable") or False
        )
        item["resultRef"] = pick(raw, "result_ref", "resultRef")
    return item


def to_tm_job_result(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "jobId": pick(raw, "job_id", "jobId", "id"),
        "taskName": pick(raw, "task_name", "taskName") or "",
        "status": pick(raw, "status") or "",
        "result": pick(raw, "result"),
    }


def to_tm_job_action(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "jobId": pick(raw, "job_id", "jobId", "id"),
        "ok": bool(pick(raw, "ok")),
        "status": pick(raw, "status"),
        "detail": pick(raw, "detail"),
    }


def to_tm_worker_status(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "running": bool(pick(raw, "running")),
        "pid": pick(raw, "pid"),
        "logFile": pick(raw, "log_file", "logFile") or "",
        "stateDir": pick(raw, "state_dir", "stateDir") or "",
        "jobsApp": pick(raw, "jobs_app", "jobsApp") or "",
    }
