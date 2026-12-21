"""Risk threshold alerts for inference outputs."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from broker.extensions import CountryCode, DataSource, PilotCase
from broker.service import broker_is_configured, create_subscription, upsert_entity
from broker.smart_models import build_air_quality_observed
from broker.subscriptions import build_threshold_subscription
from broker.validation import validate_entity_or_raise
from broker.historization import record_entity_observation
from ml.data.async_bridge import run_async, run_with_db, run_with_session
from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS
from ml.forest.risk import (
    RiskLevel,
    RiskThresholds,
    pollutant_moderate_threshold,
    pollutant_tier_for_value,
    risk_level_name,
)
from ml.inference.lstm import LstmForecastResult
from ml.inference.risk import RiskScoreResult

logger = logging.getLogger(__name__)

ALERT_SOURCE = "ml-inference-alert"
SUBSCRIPTION_NAME = "geotwin-ml-risk-alerts"


def _pilot_case_enum(pilot_case: str) -> PilotCase | None:
    try:
        return PilotCase(pilot_case)
    except ValueError:
        return None


def _country_code(value: str) -> CountryCode | None:
    try:
        return CountryCode(value)
    except ValueError:
        return None


def _require_pilot_and_country(
    *,
    pilot_case: str,
    country_code: str,
) -> tuple[PilotCase, CountryCode]:
    pilot = _pilot_case_enum(pilot_case)
    country = _country_code(country_code)
    errors: list[str] = []
    if pilot is None:
        errors.append(f"unknown pilot_case={pilot_case!r}")
    if country is None:
        errors.append(f"unknown country_code={country_code!r}")
    if errors:
        raise ValueError("; ".join(errors))
    return pilot, country


@dataclass(frozen=True, slots=True)
class ThresholdBreach:
    pilot_case: str
    pollutant: str
    value: float
    threshold: float
    risk_level: str
    source: str
    municipality: str
    country_code: str
    longitude: float
    latitude: float
    observed_at: datetime
    shap_attribution: dict[str, Any] | None = None


@dataclass
class AlertResult:
    breaches: list[ThresholdBreach] = field(default_factory=list)
    alerts_published: int = 0
    alerts_skipped_dedup: int = 0
    subscription_id: str | None = None
    errors: list[str] = field(default_factory=list)


def _recent_alert_entity_ids(
    pilot_case: str,
    *,
    dedup_hours: int,
) -> bool:
    """Return True if an alert was already published for this pilot within dedup window."""
    from sqlalchemy import select

    from db.models.ngsi_history import NgsiObservationHistory

    cutoff = datetime.now(UTC) - timedelta(hours=dedup_hours)
    entity_id = f"urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-{pilot_case}"

    async def _check(session) -> bool:
        query = (
            select(NgsiObservationHistory.id)
            .where(
                NgsiObservationHistory.entity_id == entity_id,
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


def _evaluate_pollutant(
    pilot_case: str,
    pollutant: str,
    value: float | None,
    *,
    thresholds: RiskThresholds,
    source: str,
    municipality: str,
    country_code: str,
    longitude: float,
    latitude: float,
    observed_at: datetime,
    shap_attribution: dict[str, Any] | None = None,
) -> ThresholdBreach | None:
    if value is None:
        return None

    level = pollutant_tier_for_value(pollutant, value, thresholds=thresholds)
    if level is None or level < RiskLevel.HIGH:
        return None

    threshold = pollutant_moderate_threshold(pollutant, thresholds=thresholds)
    return ThresholdBreach(
        pilot_case=pilot_case,
        pollutant=pollutant,
        value=value,
        threshold=threshold,
        risk_level=risk_level_name(level),
        source=source,
        municipality=municipality,
        country_code=country_code,
        longitude=longitude,
        latitude=latitude,
        observed_at=observed_at,
        shap_attribution=shap_attribution,
    )


def collect_threshold_breaches(
    *,
    forecasts: LstmForecastResult | None = None,
    risk_scores: RiskScoreResult | None = None,
    thresholds: RiskThresholds | None = None,
) -> list[ThresholdBreach]:
    """Identify pollutant threshold breaches from forecast and risk outputs."""
    cfg = thresholds or RiskThresholds()
    breaches: list[ThresholdBreach] = []

    if forecasts is not None:
        for point in forecasts.forecasts:
            attribution = forecasts.attributions.get(point.pilot_case)
            shap_payload = attribution.to_dict() if attribution is not None else None
            for pollutant in PRIMARY_POLLUTANT_COLUMNS:
                value = point.pollutant_value(pollutant)
                breach = _evaluate_pollutant(
                    point.pilot_case,
                    pollutant,
                    value,
                    thresholds=cfg,
                    source="lstm-forecast",
                    municipality=point.municipality,
                    country_code=point.country_code,
                    longitude=point.longitude,
                    latitude=point.latitude,
                    observed_at=point.forecast_at,
                    shap_attribution=shap_payload,
                )
                if breach is not None:
                    breaches.append(breach)

    if risk_scores is not None:
        for point in risk_scores.scores:
            if point.predicted_risk_level != "high":
                continue
            attribution = risk_scores.attributions.get(point.pilot_case)
            shap_payload = attribution.to_dict() if attribution is not None else None
            for pollutant in PRIMARY_POLLUTANT_COLUMNS:
                value = getattr(point, pollutant, None)
                breach = _evaluate_pollutant(
                    point.pilot_case,
                    pollutant,
                    value,
                    thresholds=cfg,
                    source="random-forest",
                    municipality=point.municipality,
                    country_code=point.country_code,
                    longitude=point.longitude,
                    latitude=point.latitude,
                    observed_at=point.observed_at,
                    shap_attribution=shap_payload,
                )
                if breach is not None:
                    breaches.append(breach)

    return breaches


def alert_entity(breach: ThresholdBreach) -> dict[str, Any]:
    """Build an NGSI-LD alert entity for a threshold breach."""
    pilot, country = _require_pilot_and_country(
        pilot_case=breach.pilot_case,
        country_code=breach.country_code,
    )
    local_id = f"alert-{breach.pilot_case}"
    entity = build_air_quality_observed(
        local_id,
        municipality=breach.municipality,
        pilot_case=pilot,
        country_code=country,
        data_source=DataSource.FORECAST,
        coordinates=(breach.longitude, breach.latitude),
        pm25=breach.value if breach.pollutant == "pm25" else None,
        no2=breach.value if breach.pollutant == "no2" else None,
        pm10=breach.value if breach.pollutant == "pm10" else None,
        o3=breach.value if breach.pollutant == "o3" else None,
        air_quality_index=min(500, max(0, round(breach.value * 2.5))),
        is_forecast=False,
        date_observed=breach.observed_at,
    )
    entity["alertLevel"] = {"type": "Property", "value": breach.risk_level}
    entity["thresholdBreached"] = {"type": "Property", "value": breach.pollutant}
    entity["thresholdValue"] = {"type": "Property", "value": breach.threshold}
    entity["alertSource"] = {"type": "Property", "value": breach.source}
    return entity


async def _publish_alert(entity: dict[str, Any]) -> None:
    validate_entity_or_raise(entity)
    if broker_is_configured():
        await upsert_entity(entity)

    async def _persist(session):
        await record_entity_observation(session, entity, source=ALERT_SOURCE)

    await run_with_session(_persist)


async def _ensure_risk_subscription(callback_url: str) -> str | None:
    if not broker_is_configured():
        return None
    subscription = build_threshold_subscription(
        callback_url,
        q="pm25>35",
        name=SUBSCRIPTION_NAME,
    )
    return await create_subscription(subscription)


def check_risk_thresholds(
    *,
    forecasts: LstmForecastResult | None = None,
    risk_scores: RiskScoreResult | None = None,
    thresholds: RiskThresholds | None = None,
    dedup_hours: int = 6,
    callback_url: str | None = None,
) -> AlertResult:
    """Evaluate thresholds, publish alert entities, and ensure Scorpio subscription."""
    result = AlertResult()
    breaches = collect_threshold_breaches(
        forecasts=forecasts,
        risk_scores=risk_scores,
        thresholds=thresholds,
    )
    result.breaches = breaches

    seen_pilots: set[str] = set()
    for breach in breaches:
        if breach.pilot_case in seen_pilots:
            continue
        if _recent_alert_entity_ids(breach.pilot_case, dedup_hours=dedup_hours):
            result.alerts_skipped_dedup += 1
            continue
        seen_pilots.add(breach.pilot_case)
        try:
            entity = alert_entity(breach)
            run_async(_publish_alert(entity))
            result.alerts_published += 1
            from ml.governance.proposals import create_proposal_from_alert_sync

            create_proposal_from_alert_sync(breach)

            # Cross-border federation: publish a federated copy to the peer pilot.
            # Both federate_alert and notify_peer_pilot_users are async; chain
            # them in a single run_async call to avoid nested event loops.
            try:
                from sharing.federation import federate_alert, notify_peer_pilot_users, peer_pilot

                peer = peer_pilot(breach.pilot_case)

                async def _federate_and_notify() -> None:
                    federated = await federate_alert(breach, dedup_hours=dedup_hours)
                    if federated:
                        await notify_peer_pilot_users(breach, breach.pilot_case, peer)

                run_async(_federate_and_notify())
            except Exception as federation_exc:
                logger.warning("Federation skipped for %s: %s", breach.pilot_case, federation_exc)
        except Exception as exc:
            result.errors.append(f"{breach.pilot_case}: {exc}")

    if callback_url:
        try:
            result.subscription_id = run_async(_ensure_risk_subscription(callback_url))
        except Exception as exc:
            result.errors.append(f"subscription: {exc}")

    logger.info(
        "Risk alerts: %s breaches, %s published, %s deduped",
        len(breaches),
        result.alerts_published,
        result.alerts_skipped_dedup,
    )
    return result
