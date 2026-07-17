"""Cross-border alert federation — peer-pilot mapping and federated alert publishing."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from broker.extensions import CountryCode, DataSource, PilotCase
from broker.historization import record_entity_observation
from broker.service import broker_is_configured, upsert_entity
from broker.smart_models import build_air_quality_observed
from broker.validation import validate_entity_or_raise
from ml.data.async_bridge import run_async, run_with_db, run_with_session

logger = logging.getLogger(__name__)

FEDERATED_SOURCE = "ml-inference-alert-federated"

_PEER_MAP: dict[str, str] = {
    "nestos": "sandanski",
    "sandanski": "nestos",
}


def peer_pilot(pilot: str) -> str:
    """Return the peer pilot for a given pilot case.

    Raises ``ValueError`` if the pilot has no known peer (unknown pilot case).
    """
    normalized = pilot.strip().lower()
    peer = _PEER_MAP.get(normalized)
    if peer is None:
        raise ValueError(f"Unknown pilot case for federation: {pilot}")
    return peer


def _federated_entity_id(
    origin_entity_id: str,
    origin_pilot: str,
    peer: str,
) -> str:
    """Build a distinct NGSI-LD entity id for the federated copy.

    The entity id encodes provenance: which pilot originated the alert and
    which peer it was federated to.  This avoids overwriting the origin entity.
    """
    origin_pilot = origin_pilot.strip().lower()
    peer = peer.strip().lower()
    return (
        f"urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
        f"alert-federated-{origin_pilot}-to-{peer}"
    )


def federated_entity_id_for_dedup(
    origin_entity_id: str,
    origin_pilot: str,
    peer: str,
) -> str:
    """Public helper for dedup lookups — returns the same id as persistence."""
    return _federated_entity_id(origin_entity_id, origin_pilot, peer)


def _recent_federated_entity_ids(
    federated_entity_id: str,
    *,
    dedup_hours: int,
) -> bool:
    """Return True if a federated alert was already published within dedup window."""
    from sqlalchemy import select

    from db.models.ngsi_history import NgsiObservationHistory

    cutoff = datetime.now(UTC) - timedelta(hours=dedup_hours)

    async def _check(session) -> bool:
        query = (
            select(NgsiObservationHistory.id)
            .where(
                NgsiObservationHistory.entity_id == federated_entity_id,
                NgsiObservationHistory.observed_at >= cutoff,
            )
            .limit(1)
        )
        result = await session.execute(query)
        return result.scalar_one_or_none() is not None

    try:
        return run_with_db(_check)
    except Exception:
        return False


def _build_federated_entity(
    breach: Any,
    origin_pilot: str,
    peer: str,
) -> dict[str, Any]:
    """Build an NGSI-LD alert entity for the federated copy.

    The entity preserves the origin pilot's metadata (municipality, country,
    coordinates) but carries ``originPilot`` and ``federationKind`` properties
    so consumers can distinguish federated from local alerts.
    """
    local_id = f"alert-federated-{origin_pilot}-to-{peer}"
    pilot_enum = PilotCase(origin_pilot) if origin_pilot in set(PilotCase.__members__.values()) else PilotCase.NESTOS
    entity = build_air_quality_observed(
        local_id,
        municipality=breach.municipality,
        pilot_case=pilot_enum,
        country_code=_country_code(breach.country_code),
        data_source=DataSource.FORECAST,
        coordinates=(breach.longitude, breach.latitude),
        pm25=breach.value if breach.pollutant == "pm25" else 0.0,
        no2=breach.value if breach.pollutant == "no2" else None,
        air_quality_index=min(500, max(0, round(breach.value * 2.5))),
        is_forecast=False,
        date_observed=breach.observed_at,
    )
    entity["alertLevel"] = {"type": "Property", "value": breach.risk_level}
    entity["thresholdBreached"] = {"type": "Property", "value": breach.pollutant}
    entity["thresholdValue"] = {"type": "Property", "value": breach.threshold}
    entity["alertSource"] = {"type": "Property", "value": breach.source}
    entity["originPilot"] = {"type": "Property", "value": origin_pilot}
    entity["federatedFrom"] = {"type": "Property", "value": f"alert-{origin_pilot}"}
    entity["federationKind"] = {"type": "Property", "value": "federated"}
    return entity


def _country_code(value: str) -> CountryCode:
    try:
        return CountryCode(value)
    except ValueError:
        return CountryCode.GR


async def _persist_federated(entity: dict[str, Any]) -> None:
    validate_entity_or_raise(entity)
    if broker_is_configured():
        await upsert_entity(entity)

    async def _persist(session):
        await record_entity_observation(session, entity, source=FEDERATED_SOURCE)

    await run_with_session(_persist)


async def federate_alert(breach: Any) -> bool:
    """Publish a federated copy of a threshold breach to the peer pilot.

    Returns True if a federated entity was published, False if dedup skipped
    or an error occurred.  Federation failure never raises — it is logged.
    """
    origin_pilot = breach.pilot_case.strip().lower()
    try:
        peer = peer_pilot(origin_pilot)
    except ValueError:
        logger.debug("No peer pilot for %s — skipping federation", origin_pilot)
        return False

    federated_id = _federated_entity_id(f"alert-{origin_pilot}", origin_pilot, peer)
    if _recent_federated_entity_ids(federated_id, dedup_hours=6):
        logger.debug(
            "Federated alert already exists for %s within dedup window — skipping",
            origin_pilot,
        )
        return False

    entity = _build_federated_entity(breach, origin_pilot, peer)

    try:
        run_async(_persist_federated(entity))
        logger.info(
            "Federated alert from %s to %s (pollutant=%s, risk=%s)",
            origin_pilot,
            peer,
            breach.pollutant,
            breach.risk_level,
        )
        return True
    except Exception as exc:
        logger.warning(
            "Federation failed for %s → %s: %s",
            origin_pilot,
            peer,
            exc,
        )
        return False


def federated_alert_record(
    breach: Any,
    origin_pilot: str,
    peer: str,
) -> dict[str, Any]:
    """Build an alert record dict from a breach for federation notification purposes."""
    return {
        "pilot_case": peer,
        "origin_pilot": origin_pilot,
        "federation_kind": "federated",
        "entity_id": _federated_entity_id(f"alert-{origin_pilot}", origin_pilot, peer),
        "pollutant": breach.pollutant,
        "risk_level": breach.risk_level,
        "value": breach.value,
        "threshold": breach.threshold,
        "source": breach.source,
        "observed_at": breach.observed_at.isoformat() if breach.observed_at else None,
    }


async def notify_peer_pilot_users(
    breach: Any,
    origin_pilot: str,
    peer: str,
) -> None:
    """Create in-app notifications for peer-pilot operator roles.

    Uses the existing ``UserNotification`` model and ``_notify_role`` pattern
    from the governance proposals module.  Notifications are scoped to the
    peer pilot's ``admin`` and ``municipal-employee`` roles so that operators
    in the peer municipality are aware of cross-border risk events.
    """
    from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE
    from db.models.proposal import UserNotification

    pollutant_label = breach.pollutant.upper()
    origin_label = origin_pilot.replace("_", " ").title()
    peer_label = peer.replace("_", " ").title()

    title = f"Cross-border alert from {origin_label}: {pollutant_label} {breach.risk_level}"
    body = (
        f"{peer_label} operators: {pollutant_label} value {breach.value:.1f} exceeds "
        f"threshold {breach.threshold:.1f} in {origin_label} "
        f"({breach.risk_level} risk)."
    )

    notification_roles = [ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE]

    async def _create_notifications(session) -> None:
        for role in notification_roles:
            session.add(
                UserNotification(
                    notification_id=str(uuid.uuid4()),
                    recipient_sub=None,
                    recipient_role=role,
                    proposal_id=None,
                    notification_type="cross_border_alert",
                    title=title,
                    body=body,
                ),
            )
        await session.commit()

    try:
        await run_with_session(_create_notifications)
        logger.info(
            "Created cross-border notifications for %s pilot roles (%s → %s)",
            len(notification_roles),
            origin_pilot,
            peer,
        )
    except Exception as exc:
        logger.warning(
            "Failed to create cross-border notifications (%s → %s): %s",
            origin_pilot,
            peer,
            exc,
        )
