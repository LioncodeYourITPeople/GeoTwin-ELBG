"""Publish inference outputs to Scorpio and TimescaleDB."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from broker.extensions import CountryCode, DataSource, PilotCase
from broker.service import broker_is_configured, upsert_entity
from broker.smart_models import build_air_quality_observed
from broker.historization import record_entity_observation
from broker.validation import validate_entity_or_raise
from catalog.prov import InferenceProvenance, attach_entity_provenance
from ml.data.async_bridge import run_async, run_with_session
from ml.inference.lstm import ForecastPoint, LstmForecastResult
from ml.inference.risk import RiskScorePoint, RiskScoreResult

logger = logging.getLogger(__name__)

INFERENCE_SOURCE = "ml-inference"


@dataclass
class PublishResult:
    entities_published: int = 0
    entities_historized: int = 0
    errors: list[str] = field(default_factory=list)
    entity_ids: list[str] = field(default_factory=list)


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


def _aqi_from_pm25(pm25: float | None) -> int:
    if pm25 is None:
        return 0
    return min(500, max(0, round(pm25 * 2.5)))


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


def forecast_entity(
    point: ForecastPoint,
    *,
    provenance: InferenceProvenance | None = None,
) -> dict[str, Any]:
    """Build an NGSI-LD AirQualityObserved entity for a forecast point."""
    pilot, country = _require_pilot_and_country(
        pilot_case=point.pilot_case,
        country_code=point.country_code,
    )
    local_id = f"forecast-{point.pilot_case}-{point.horizon_hours}h"
    entity = build_air_quality_observed(
        local_id,
        municipality=point.municipality,
        pilot_case=pilot,
        country_code=country,
        data_source=DataSource.FORECAST,
        coordinates=(point.longitude, point.latitude),
        pm25=point.pm25,
        no2=point.no2,
        pm10=point.pm10,
        o3=point.o3,
        air_quality_index=_aqi_from_pm25(point.pm25),
        is_forecast=True,
        forecast_horizon_hours=point.horizon_hours,
        date_observed=point.forecast_at,
    )
    return attach_entity_provenance(entity, provenance)


def risk_entity(
    point: RiskScorePoint,
    *,
    provenance: InferenceProvenance | None = None,
) -> dict[str, Any]:
    """Build an NGSI-LD AirQualityObserved entity for a risk score."""
    pilot, country = _require_pilot_and_country(
        pilot_case=point.pilot_case,
        country_code=point.country_code,
    )
    local_id = f"risk-{point.pilot_case}"
    entity = build_air_quality_observed(
        local_id,
        municipality=point.municipality,
        pilot_case=pilot,
        country_code=country,
        data_source=DataSource.FORECAST,
        coordinates=(point.longitude, point.latitude),
        pm25=point.pm25 or 0.0,
        no2=point.no2,
        pm10=point.pm10,
        o3=point.o3,
        air_quality_index=_aqi_from_pm25(point.pm25),
        is_forecast=False,
        date_observed=point.observed_at,
    )
    entity["vulnerabilityScore"] = {
        "type": "Property",
        "value": round(point.vulnerability_score, 4),
    }
    entity["predictedRiskLevel"] = {
        "type": "Property",
        "value": point.predicted_risk_level,
    }
    return attach_entity_provenance(entity, provenance)


async def _publish_entities(entities: list[dict[str, Any]]) -> PublishResult:
    result = PublishResult()
    for entity in entities:
        entity_id = str(entity.get("id", ""))
        try:
            validate_entity_or_raise(entity)
            if broker_is_configured():
                await upsert_entity(entity)

            async def _persist(session):
                await record_entity_observation(session, entity, source=INFERENCE_SOURCE)

            await run_with_session(_persist)
            result.entities_published += 1
            result.entities_historized += 1
            result.entity_ids.append(entity_id)
        except Exception as exc:
            message = f"{entity_id}: {exc}"
            logger.error("Failed to publish entity: %s", message)
            result.errors.append(message)
    return result


def _build_entities(
    points: list[Any],
    builder,
    *,
    provenance: InferenceProvenance | None,
    kind: str,
) -> tuple[list[dict[str, Any]], list[str]]:
    entities: list[dict[str, Any]] = []
    errors: list[str] = []
    for point in points:
        try:
            entities.append(builder(point, provenance=provenance))
        except ValueError as exc:
            message = f"{kind} {getattr(point, 'pilot_case', '?')}: {exc}"
            logger.warning("Skipping publish for invalid identity: %s", message)
            errors.append(message)
    return entities, errors


def publish_forecasts(
    forecast: LstmForecastResult,
    *,
    provenance: InferenceProvenance | None = None,
) -> PublishResult:
    """Publish LSTM forecast entities to Scorpio and TimescaleDB."""
    entities, build_errors = _build_entities(
        forecast.forecasts,
        forecast_entity,
        provenance=provenance,
        kind="forecast",
    )
    if not entities:
        return PublishResult(
            errors=build_errors or ["No forecast entities to publish"],
        )
    result = run_async(_publish_entities(entities))
    result.errors = build_errors + result.errors
    return result


def publish_risk_scores(
    risk: RiskScoreResult,
    *,
    provenance: InferenceProvenance | None = None,
) -> PublishResult:
    """Publish RF risk score entities to Scorpio and TimescaleDB."""
    entities, build_errors = _build_entities(
        risk.scores,
        risk_entity,
        provenance=provenance,
        kind="risk",
    )
    if not entities:
        return PublishResult(
            errors=build_errors or ["No risk score entities to publish"],
        )
    result = run_async(_publish_entities(entities))
    result.errors = build_errors + result.errors
    return result
