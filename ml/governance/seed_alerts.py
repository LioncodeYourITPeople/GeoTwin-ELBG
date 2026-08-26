"""Seed demo risk alerts for the Alerts page and map overlay."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from broker.historization import record_entity_observation
from db.models.ngsi_history import NgsiObservationHistory
from map.facility_alerts import DEFAULT_ALERT_MAX_AGE_HOURS
from ml.data.async_bridge import run_with_db
from ml.governance.proposals import create_proposal_from_alert
from ml.inference.alerts import ALERT_SOURCE, ThresholdBreach, alert_entity
from sharing.federation import (
    FEDERATED_SOURCE,
    build_federated_alert_entity,
    peer_pilot,
)

logger = logging.getLogger(__name__)

DEMO_ALERT_SOURCE = "demo-seed-alert"


@dataclass(frozen=True, slots=True)
class DemoAlertSpec:
    key: str
    pilot_case: str
    pollutant: str
    value: float
    threshold: float
    risk_level: str
    municipality: str
    country_code: str
    longitude: float
    latitude: float
    federate: bool = False


def _demo_alert_specs() -> list[DemoAlertSpec]:
    return [
        DemoAlertSpec(
            key="nestos-pm25",
            pilot_case="nestos",
            pollutant="pm25",
            value=48.2,
            threshold=35.0,
            risk_level="high",
            municipality="Nestos",
            country_code="GR",
            longitude=24.6917,
            latitude=41.0653,
            federate=True,
        ),
        DemoAlertSpec(
            key="sandanski-no2",
            pilot_case="sandanski",
            pollutant="no2",
            value=62.0,
            threshold=40.0,
            risk_level="high",
            municipality="Sandanski",
            country_code="BG",
            longitude=23.2825,
            latitude=41.5667,
            federate=False,
        ),
    ]


def _observed_at(*, fresh: bool, offset_seconds: int = 0) -> datetime:
    base = datetime.now(UTC).replace(microsecond=0)
    if fresh:
        # Unique second so (entity_id, observed_at) inserts and proposals get new source_ids.
        stamp = base - timedelta(seconds=offset_seconds)
        # Fold in a small unique offset from uuid bits without breaking max-age window.
        jitter = int(uuid.uuid4().hex[:4], 16) % 50
        return stamp - timedelta(seconds=jitter)
    return base - timedelta(seconds=offset_seconds)


def _breach_from_spec(spec: DemoAlertSpec, observed_at: datetime) -> ThresholdBreach:
    return ThresholdBreach(
        pilot_case=spec.pilot_case,
        pollutant=spec.pollutant,
        value=spec.value,
        threshold=spec.threshold,
        risk_level=spec.risk_level,
        source=DEMO_ALERT_SOURCE,
        municipality=spec.municipality,
        country_code=spec.country_code,
        longitude=spec.longitude,
        latitude=spec.latitude,
        observed_at=observed_at,
    )


def _local_entity_id(pilot_case: str) -> str:
    return f"urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-{pilot_case}"


async def _has_recent_alert(
    session: AsyncSession,
    entity_id: str,
    *,
    source: str,
    max_age_hours: int = DEFAULT_ALERT_MAX_AGE_HOURS,
) -> bool:
    cutoff = datetime.now(UTC) - timedelta(hours=max_age_hours)
    query = (
        select(NgsiObservationHistory.id)
        .where(
            NgsiObservationHistory.entity_id == entity_id,
            NgsiObservationHistory.source == source,
            NgsiObservationHistory.observed_at >= cutoff,
        )
        .limit(1)
    )
    result = await session.execute(query)
    return result.scalar_one_or_none() is not None


async def seed_demo_alerts(
    session: AsyncSession,
    *,
    fresh: bool = False,
) -> dict[str, list[str]]:
    """Historize demo alerts (local + optional federated) and create proposals.

    Idempotent when ``fresh`` is False: skips entity ids that already have an
    active alert within the default max-age window. Matching ``inference_alert``
    proposals are created for local (origin) alerts only.
    """
    created_entities: list[str] = []
    skipped_entities: list[str] = []
    created_proposals: list[str] = []
    skipped_proposals: list[str] = []

    for index, spec in enumerate(_demo_alert_specs()):
        observed_at = _observed_at(fresh=fresh, offset_seconds=index)
        breach = _breach_from_spec(spec, observed_at)
        local_id = _local_entity_id(spec.pilot_case)

        if not fresh and await _has_recent_alert(
            session, local_id, source=ALERT_SOURCE
        ):
            skipped_entities.append(local_id)
            logger.info("Skipped existing demo alert %s", local_id)
        else:
            entity = alert_entity(breach)
            row = await record_entity_observation(
                session,
                entity,
                source=ALERT_SOURCE,
                replace_existing=fresh,
            )
            if row is None and not fresh:
                skipped_entities.append(local_id)
            else:
                created_entities.append(local_id)
                logger.info("Seeded demo alert %s", local_id)

            proposal = await create_proposal_from_alert(session, breach)
            if proposal is None:
                source_id = (
                    f"{breach.pilot_case}:{breach.pollutant}:"
                    f"{breach.observed_at.isoformat()}"
                )
                skipped_proposals.append(source_id)
            else:
                created_proposals.append(proposal.proposal_id)

        if not spec.federate:
            continue

        try:
            peer = peer_pilot(spec.pilot_case)
        except ValueError:
            continue

        federated = build_federated_alert_entity(breach, spec.pilot_case, peer)
        federated_id = str(federated.get("id") or "")
        if not federated_id:
            continue

        if not fresh and await _has_recent_alert(
            session, federated_id, source=FEDERATED_SOURCE
        ):
            skipped_entities.append(federated_id)
            logger.info("Skipped existing federated demo alert %s", federated_id)
            continue

        row = await record_entity_observation(
            session,
            federated,
            source=FEDERATED_SOURCE,
            replace_existing=fresh,
        )
        if row is None and not fresh:
            skipped_entities.append(federated_id)
        else:
            created_entities.append(federated_id)
            logger.info("Seeded federated demo alert %s", federated_id)

    return {
        "created": created_entities,
        "skipped": skipped_entities,
        "proposals_created": created_proposals,
        "proposals_skipped": skipped_proposals,
    }


def seed_demo_alerts_sync(*, fresh: bool = False) -> dict[str, list[str]]:
    async def _seed(session: AsyncSession) -> dict[str, list[str]]:
        return await seed_demo_alerts(session, fresh=fresh)

    return run_with_db(_seed)
