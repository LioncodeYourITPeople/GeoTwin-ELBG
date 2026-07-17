"""Join active risk alerts onto vulnerable-facility map features."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from broker.ngsi_attrs import infer_pilot_case, ngsi_property_value
from db.models.ngsi_history import NgsiObservationHistory
from ml.inference.alerts import ALERT_SOURCE
from sharing.federation import FEDERATED_SOURCE, parse_federated_entity_id

DEFAULT_ALERT_MAX_AGE_HOURS = 6

_FEDERATION_KIND_LOCAL = "local"
_FEDERATION_KIND_FEDERATED = "federated"


def _payload_float(payload: dict[str, Any], key: str) -> float | None:
    value = ngsi_property_value(payload, key)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def alert_record_from_history_row(row: NgsiObservationHistory) -> dict[str, Any] | None:
    """Build an alert record dict from a historized observation row.

    For federated rows the **visibility** ``pilot_case`` is derived from the
    entity id suffix ``…-to-{peer}`` so that ``allowed_pilots`` filtering
    matches the peer pilot's users.
    """
    payload = row.payload if isinstance(row.payload, dict) else {}

    is_federated = row.source == FEDERATED_SOURCE
    origin_pilot_raw = ngsi_property_value(payload, "originPilot")

    # --- Derive pilots ------------------------------------------------
    if is_federated:
        parsed = parse_federated_entity_id(row.entity_id)
        if parsed is not None:
            origin_pilot, visible_pilot = parsed
        elif origin_pilot_raw:
            # Fallback: infer peer from originPilot property
            origin_pilot = origin_pilot_raw.strip().lower()
            try:
                from sharing.federation import peer_pilot as _peer_pilot

                visible_pilot = _peer_pilot(origin_pilot)
            except ValueError:
                visible_pilot = origin_pilot
        else:
            # Last resort: fall back to NGSI pilotCase (wrong but non-crashing)
            raw_pilot = infer_pilot_case(payload)
            if not raw_pilot and ":alert-" in row.entity_id:
                raw_pilot = row.entity_id.rsplit("alert-", maxsplit=1)[-1]
            if not raw_pilot:
                return None
            origin_pilot = str(raw_pilot).strip().lower()
            visible_pilot = origin_pilot
        federation_kind = _FEDERATION_KIND_FEDERATED
    else:
        raw_pilot = infer_pilot_case(payload)
        if not raw_pilot and ":alert-" in row.entity_id:
            raw_pilot = row.entity_id.rsplit("alert-", maxsplit=1)[-1]
        if not raw_pilot:
            return None
        visible_pilot = str(raw_pilot).strip().lower()
        origin_pilot = visible_pilot
        federation_kind = _FEDERATION_KIND_LOCAL

    # --- Alert attributes ---------------------------------------------
    pollutant = ngsi_property_value(payload, "thresholdBreached")
    if pollutant is None:
        pollutant = "pm25"
    level = ngsi_property_value(payload, "alertLevel") or "high"
    source = ngsi_property_value(payload, "alertSource") or row.source
    value = _payload_float(payload, "pm25")
    if value is None:
        value = _payload_float(payload, "no2")
    threshold = _payload_float(payload, "thresholdValue")

    return {
        "pilot_case": visible_pilot,
        "entity_id": row.entity_id,
        "pollutant": str(pollutant),
        "risk_level": str(level),
        "value": value,
        "threshold": threshold,
        "source": str(source),
        "observed_at": row.observed_at.isoformat() if row.observed_at else None,
        "origin_pilot": origin_pilot,
        "federation_kind": federation_kind,
    }


async def fetch_active_alerts(
    session: AsyncSession,
    *,
    max_age_hours: int = DEFAULT_ALERT_MAX_AGE_HOURS,
    allowed_pilots: tuple[str, ...] | None = None,
) -> list[dict[str, Any]]:
    """Return the latest alert per origin within the dedup window.

    Includes both local alerts (``ml-inference-alert``) and cross-border
    federated alerts (``ml-inference-alert-federated``).  Keys by
    ``(federation_kind, origin_pilot)`` so that a Nestos user with both a
    local Nestos alert **and** a federated Sandanski→Nestos alert sees both.
    """
    cutoff = datetime.now(UTC) - timedelta(hours=max_age_hours)
    query = (
        select(NgsiObservationHistory)
        .where(
            NgsiObservationHistory.source.in_([ALERT_SOURCE, FEDERATED_SOURCE]),
            NgsiObservationHistory.observed_at >= cutoff,
            NgsiObservationHistory.entity_id.like("%:alert-%"),
        )
        .order_by(NgsiObservationHistory.observed_at.desc())
    )
    result = await session.execute(query)
    rows = result.scalars().all()

    allowed = {pilot.lower() for pilot in allowed_pilots} if allowed_pilots else None
    # Key: (federation_kind, origin_pilot) → latest record
    latest_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        record = alert_record_from_history_row(row)
        if record is None:
            continue
        # Filter by the **visibility** pilot_case (peer for federated, origin for local)
        visibility_pilot = record["pilot_case"]
        if allowed is not None and visibility_pilot not in allowed:
            continue
        key = (record["federation_kind"], record["origin_pilot"])
        if key not in latest_by_key:
            latest_by_key[key] = record
    return list(latest_by_key.values())


def enrich_facility_features_with_alerts(
    feature_collection: dict[str, Any],
    alerts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Attach same-pilot alert properties onto PointOfInterest features.

    Federated alerts are matched by ``pilot_case`` (the peer pilot where
    they are visible) and carry provenance metadata so the UI can label
    them distinctly from local alerts.
    """
    # Build a list of alerts per pilot (a pilot may have both local + federated)
    by_pilot: dict[str, list[dict[str, Any]]] = {}
    for item in alerts:
        pilot_key = str(item["pilot_case"]).lower()
        by_pilot.setdefault(pilot_key, []).append(item)

    features = feature_collection.get("features") or []
    enriched: list[dict[str, Any]] = []
    for feature in features:
        if not isinstance(feature, dict):
            continue
        props = dict(feature.get("properties") or {})
        pilot = props.get("pilot_region") or props.get("pilot_case")
        pilot_key = str(pilot).strip().lower() if pilot else ""
        pilot_alerts = by_pilot.get(pilot_key, [])
        if pilot_alerts:
            # Prefer the local alert for map enrichment (awareness), but
            # surface federated provenance if only a federated alert exists.
            local_alerts = [a for a in pilot_alerts if a.get("federation_kind") == "local"]
            alert = local_alerts[0] if local_alerts else pilot_alerts[0]
            props["alert_active"] = True
            props["alert_level"] = alert.get("risk_level")
            props["alert_pollutant"] = alert.get("pollutant")
            props["alert_value"] = alert.get("value")
            props["alert_threshold"] = alert.get("threshold")
            props["alert_source"] = alert.get("source")
            props["alert_observed_at"] = alert.get("observed_at")
            props["alert_entity_id"] = alert.get("entity_id")
            props["alert_federation_kind"] = alert.get("federation_kind", "local")
            props["alert_origin_pilot"] = alert.get("origin_pilot", pilot_key)
        else:
            props["alert_active"] = False
        enriched.append(
            {
                **feature,
                "properties": props,
            },
        )
    return {
        "type": "FeatureCollection",
        "features": enriched,
    }
