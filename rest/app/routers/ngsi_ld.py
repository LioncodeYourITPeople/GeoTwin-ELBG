"""NGSI-LD context broker routes (Scorpio + Smart Data Models)."""

import logging
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases
from sharing.access import expanded_pilot_cases
from broker.config import get_broker_settings
from broker.exceptions import BrokerError
from broker.fastapi import broker_http_exception
from broker.flow import run_data_flow_test, seed_demo_entities, register_geotwin_subscriptions
from broker.historization import (
    count_observations,
    count_observations_by_entity_type,
    historization_status,
    latest_observation_at,
    list_observations,
    list_recent_observations,
    record_entity_observation,
)
from broker.observations import flatten_observation
from broker.service import broker_is_configured
from broker.smart_models import geotwin_demo_entities
from broker.entity_utils import compact_entity, ensure_entity_type, infer_entity_type
from broker.validation import validate_entity

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAdmin, RequireAuthenticated, RequireOperator
from app.schemas.jobs import JobEnqueueResponse
from app.schemas.ngsi_ld import (
    FlowTestResponse,
    FlatObservationItem,
    HistorizationStatusResponse,
    NotificationIngestResponse,
    ObservationHistoryItem,
    ObservationHistoryResponse,
    ObservationListResponse,
    ObservationSummaryResponse,
    ObservationTypeSummary,
    SeedEntitiesResponse,
    SeedSyntheticRequest,
    SeedSyntheticResponse,
    SubscriptionSetupResponse,
)
from sources.data_modeller.ingest import seed_synthetic_from_data_modeller
from sources.exceptions import SourceNotConfiguredError, SourceOperationError
from tasks.ops import run_flow_test as defer_flow_test

router = APIRouter(prefix="/ngsi-ld", tags=["ngsi-ld"])
logger = logging.getLogger(__name__)

OBSERVATION_ENTITY_TYPES = (
    "AirQualityObserved",
    "WeatherObserved",
    "PointOfInterest",
)


def _resolve_pilot_filter(
    user: User,
    pilot_case: str | None,
    allowed: tuple[str, ...],
) -> tuple[str, ...]:
    if pilot_case:
        normalized = pilot_case.strip().lower()
        if normalized not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Pilot case '{pilot_case}' is not in your scope",
            )
        return (normalized,)
    return allowed


async def _allowed_pilots_for_user(
    session: AsyncSession,
    user: User,
) -> tuple[str, ...]:
    base = allowed_pilot_cases(user)
    return await expanded_pilot_cases(session, user, base)


def _flat_item(row_data: dict) -> FlatObservationItem:
    observed_at = row_data["observed_at"]
    created_at = row_data["created_at"]
    return FlatObservationItem(
        id=row_data["id"],
        entity_id=row_data["entity_id"],
        entity_type=row_data["entity_type"],
        observed_at=observed_at.isoformat() if hasattr(observed_at, "isoformat") else str(observed_at),
        source=row_data["source"],
        created_at=created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at),
        pilot_case=row_data.get("pilot_case"),
        municipality=row_data.get("municipality"),
        data_source=row_data.get("data_source"),
        pm25=row_data.get("pm25"),
        pm10=row_data.get("pm10"),
        no2=row_data.get("no2"),
        o3=row_data.get("o3"),
        so2=row_data.get("so2"),
        air_quality_index=row_data.get("air_quality_index"),
        is_forecast=row_data.get("is_forecast"),
        forecast_horizon_hours=row_data.get("forecast_horizon_hours"),
        temperature=row_data.get("temperature"),
        relative_humidity=row_data.get("relative_humidity"),
        wind_speed=row_data.get("wind_speed"),
        name=row_data.get("name"),
        category=row_data.get("category"),
        facility_type=row_data.get("facility_type"),
        vulnerability_score=row_data.get("vulnerability_score"),
    )


def _require_broker() -> None:
    if not broker_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scorpio broker integration is disabled",
        )


def _verify_notification_secret(
    x_geotwin_notification_secret: str | None = Header(default=None),
) -> None:
    settings = get_broker_settings()
    if not settings.notification_secret:
        return
    if x_geotwin_notification_secret != settings.notification_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid notification secret",
        )


def _extract_notification_entities(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]

    if not isinstance(payload, dict):
        return []

    data = payload.get("data")
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]

    if payload.get("type") and payload.get("id"):
        return [payload]

    return []


@router.post("/notifications", response_model=NotificationIngestResponse)
async def receive_notification(
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    _: None = Depends(_verify_notification_secret),
) -> NotificationIngestResponse:
    """Scorpio subscription callback — historizes observations to TimescaleDB."""
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        ) from exc

    entities = _extract_notification_entities(payload)
    settings = get_broker_settings()
    stored = 0
    for raw_entity in entities:
        # Scorpio attribute notifications often omit ``type``; infer from URN/@type.
        entity = compact_entity(ensure_entity_type(raw_entity))
        if not infer_entity_type(entity):
            logger.warning(
                "Skipping NGSI notification entity without resolvable type: %s",
                entity.get("id"),
            )
            continue
        result = validate_entity(entity)
        if result.warnings:
            logger.warning(
                "NGSI entity validation warnings for %s: %s",
                entity.get("id"),
                result.warnings,
            )
        if not result.valid:
            if settings.strict_validation:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"errors": result.errors},
                )
            logger.warning(
                "NGSI entity validation errors for %s: %s",
                entity.get("id"),
                result.errors,
            )
        try:
            await record_entity_observation(session, entity, source="notification")
        except ValueError as exc:
            logger.warning(
                "Skipping NGSI notification entity %s: %s",
                entity.get("id"),
                exc,
            )
            continue
        stored += 1

    return NotificationIngestResponse(received=len(entities), stored=stored)


@router.post("/seed", response_model=SeedEntitiesResponse)
async def seed_entities(
    _user: Annotated[User, Depends(RequireOperator)],
) -> SeedEntitiesResponse:
    _require_broker()
    try:
        count = await seed_demo_entities()
        return SeedEntitiesResponse(
            seeded=count,
            entity_ids=[entity["id"] for entity in geotwin_demo_entities()],
        )
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc


@router.post("/seed/synthetic", response_model=SeedSyntheticResponse)
async def seed_synthetic_entities(
    body: SeedSyntheticRequest,
    _user: Annotated[User, Depends(RequireOperator)],
) -> SeedSyntheticResponse:
    _require_broker()
    try:
        outcome = await seed_synthetic_from_data_modeller(
            reference_names=body.reference_names,
            records_per_schema=body.records_per_schema,
            pilot_case=body.pilot_case,
        )
    except SourceNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except SourceOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
    return SeedSyntheticResponse(
        seeded=outcome.seeded,
        entity_ids=outcome.entity_ids,
        skipped=outcome.skipped,
        warnings=outcome.warnings,
    )


@router.post("/subscriptions/geotwin", response_model=SubscriptionSetupResponse)
async def setup_geotwin_subscriptions(
    _user: Annotated[User, Depends(RequireOperator)],
) -> SubscriptionSetupResponse:
    _require_broker()
    settings = get_broker_settings()
    try:
        registered = await register_geotwin_subscriptions()
        return SubscriptionSetupResponse(
            registered=registered,
            callback_url=settings.notification_endpoint,
        )
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc


@router.post("/subscriptions/bootstrap", response_model=SubscriptionSetupResponse)
async def bootstrap_subscriptions(
    _user: Annotated[User, Depends(RequireOperator)],
) -> SubscriptionSetupResponse:
    """Generic Twin Manager bootstrap — same as POST /subscriptions/geotwin."""
    return await setup_geotwin_subscriptions(_user)


@router.get("/historization", response_model=HistorizationStatusResponse)
async def read_historization_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> HistorizationStatusResponse:
    status_map = historization_status()
    return HistorizationStatusResponse(**status_map)


@router.get("/history", response_model=ObservationHistoryResponse)
async def read_observation_history(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    entity_type: str | None = None,
    limit: int = 20,
    session: AsyncSession = Depends(get_async_session),
) -> ObservationHistoryResponse:
    rows = await list_recent_observations(session, entity_type=entity_type, limit=limit)
    items = [
        ObservationHistoryItem(
            id=row.id,
            entity_id=row.entity_id,
            entity_type=row.entity_type,
            observed_at=row.observed_at.isoformat(),
            source=row.source,
            created_at=row.created_at.isoformat(),
            payload=row.payload,
        )
        for row in rows
    ]
    return ObservationHistoryResponse(items=items)


@router.get("/observations/summary", response_model=ObservationSummaryResponse)
async def read_observations_summary(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    pilot_case: str | None = None,
) -> ObservationSummaryResponse:
    pilot_cases = _resolve_pilot_filter(
        user,
        pilot_case,
        await _allowed_pilots_for_user(session, user),
    )
    counts = await count_observations_by_entity_type(session, pilot_cases=pilot_cases)
    by_type: list[ObservationTypeSummary] = []
    total = 0
    for entity_type in OBSERVATION_ENTITY_TYPES:
        count = int(counts.get(entity_type, 0))
        total += count
        latest = await latest_observation_at(
            session,
            entity_type=entity_type,
            pilot_cases=pilot_cases,
        )
        by_type.append(
            ObservationTypeSummary(
                entity_type=entity_type,
                count=count,
                latest_observed_at=latest.isoformat() if latest else None,
            ),
        )
    return ObservationSummaryResponse(
        total=total,
        by_type=by_type,
        pilot_cases=list(pilot_cases),
    )


@router.get("/observations", response_model=ObservationListResponse)
async def read_observations(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    entity_type: str | None = None,
    pilot_case: str | None = None,
    since: str | None = None,
    until: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ObservationListResponse:
    pilot_cases = _resolve_pilot_filter(
        user,
        pilot_case,
        await _allowed_pilots_for_user(session, user),
    )
    if entity_type and entity_type not in OBSERVATION_ENTITY_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported entity_type '{entity_type}'",
        )

    since_dt = None
    until_dt = None
    try:
        if since:
            since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
        if until:
            until_dt = datetime.fromisoformat(until.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid since/until timestamp (use ISO-8601)",
        ) from exc

    bounded_limit = max(1, min(limit, 200))
    bounded_offset = max(0, offset)
    rows = await list_observations(
        session,
        entity_type=entity_type,
        pilot_cases=pilot_cases,
        since=since_dt,
        until=until_dt,
        limit=bounded_limit,
        offset=bounded_offset,
    )
    total = await count_observations(
        session,
        entity_type=entity_type,
        pilot_cases=pilot_cases,
        since=since_dt,
        until=until_dt,
    )
    items = [_flat_item(flatten_observation(row)) for row in rows]
    return ObservationListResponse(
        items=items,
        total=total,
        limit=bounded_limit,
        offset=bounded_offset,
    )


@router.post("/flow-test")
async def run_flow_test(
    _user: Annotated[User, Depends(RequireAdmin)],
    session: AsyncSession = Depends(get_async_session),
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> FlowTestResponse | JobEnqueueResponse:
    if not sync:
        job_id = await defer_flow_test.defer_async()
        return JobEnqueueResponse(
            job_id=job_id,
            task="flow:run_flow_test",
            action="flow-test",
        )
    report = await run_data_flow_test(session)
    return FlowTestResponse.from_report(report)
