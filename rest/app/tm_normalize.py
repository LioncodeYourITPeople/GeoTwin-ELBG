"""CamelCase / items-envelope helpers for Twin Manager v1 adapters."""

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