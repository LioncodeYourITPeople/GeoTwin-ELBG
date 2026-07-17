"""Join active risk alerts onto vulnerable-facility map features."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from broker.ngsi_attrs import infer_pilot_case, ngsi_property_value
from db.models.ngsi_history import NgsiObservationHistory
from ml.inference.alerts import ALERT_SOURCE
from sharing.federation import FEDERATED_SOURCE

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
    payload = row.payload if isinstance(row.payload, dict) else {}
    pilot = infer_pilot_case(payload)
    if not pilot and ":alert-" in row.entity_id:
        pilot = row.entity_id.rsplit("alert-", maxsplit=1)[-1]
    if not pilot:
        return None

    pollutant = ngsi_property_value(payload, "thresholdBreached")
    if pollutant is None:
        pollutant = "pm25"
    level = ngsi_property_value(payload, "alertLevel") or "high"
    source = ngsi_property_value(payload, "alertSource") or row.source
    value = _payload_float(payload, "pm25")
    if value is None:
        value = _payload_float(payload, "no2")
    threshold = _payload_float(payload, "thresholdValue")

    # Federation metadata
    is_federated = row.source == FEDERATED_SOURCE
    origin_pilot = ngsi_property_value(payload, "originPilot")
    federation_kind = ngsi_property_value(payload, "federationKind")

    if is_federated and not federation_kind:
        federation_kind = _FEDERATION_KIND_FEDERATED

    if not is_federated and not federation_kind:
        federation_kind = _FEDERATION_KIND_LOCAL

    # For federated alerts, pilot_case is the *peer* pilot (where the alert
    # is visible), while origin_pilot records where the breach occurred.
    if is_federated and origin_pilot:
        visible_pilot = origin_pilot.strip().lower()
    else:
        visible_pilot = str(pilot).strip().lower()

    result: dict[str, Any] = {
        "pilot_case": visible_pilot,
        "entity_id": row.entity_id,
        "pollutant": str(pollutant),
        "risk_level": str(level),
        "value": value,
        "threshold": threshold,
        "source": str(source),
        "observed_at": row.observed_at.isoformat() if row.observed_at else None,
        "origin_pilot": str(origin_pilot).strip().lower() if origin_pilot else visible_pilot,
        "federation_kind": federation_kind or _FEDERATION_KIND_LOCAL,
    }
    return result


async def fetch_active_alerts(
    session: AsyncSession,
    *,
    max_age_hours: int = DEFAULT_ALERT_MAX_AGE_HOURS,
    allowed_pilots: tuple[str, ...] | None = None,
) -> list[dict[str, Any]]:
    """Return the latest alert per pilot within the dedup window.

    Includes both local alerts (``ml-inference-alert``) and cross-border
    federated alerts (``ml-inference-alert-federated``).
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
    latest_by_pilot: dict[str, dict[str, Any]] = {}
    for row in rows:
        record = alert_record_from_history_row(row)
        if record is None:
            continue
        pilot = record["pilot_case"]
        if allowed is not None and pilot not in allowed:
            continue
        if pilot not in latest_by_pilot:
            latest_by_pilot[pilot] = record
    return list(latest_by_pilot.values())


def enrich_facility_features_with_alerts(
    feature_collection: dict[str, Any],
    alerts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Attach same-pilot alert properties onto PointOfInterest features.

    Federated alerts are matched by ``pilot_case`` (the peer pilot where
    they are visible) and carry provenance metadata so the UI can label
    them distinctly from local alerts.
    """
    by_pilot = {str(item["pilot_case"]).lower(): item for item in alerts}
    features = feature_collection.get("features") or []
    enriched: list[dict[str, Any]] = []
    for feature in features:
        if not isinstance(feature, dict):
            continue
        props = dict(feature.get("properties") or {})
        pilot = props.get("pilot_region") or props.get("pilot_case")
        pilot_key = str(pilot).strip().lower() if pilot else ""
        alert = by_pilot.get(pilot_key)
        if alert:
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
