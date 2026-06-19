"""NGSI-LD context broker routes (Scorpio + Smart Data Models)."""

import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from broker.config import get_broker_settings
from broker.exceptions import BrokerError, BrokerNotConfiguredError
from broker.fastapi import broker_http_exception
from broker.flow import run_data_flow_test, seed_demo_entities, register_geotwin_subscriptions
from broker.historization import (
    historization_status,
    list_recent_observations,
    record_entity_observation,
)
from broker.schemas import EntityQuery
from broker.service import broker_is_configured, query_entities
from broker.smart_models import geotwin_demo_entities
from broker.validation import validate_entity

from app.dependencies.auth import User, get_current_user
from app.dependencies.database import get_async_session
from app.schemas.ngsi_ld import (
    FlowTestResponse,
    HistorizationStatusResponse,
    NotificationIngestResponse,
    ObservationHistoryItem,
    ObservationHistoryResponse,
    SeedEntitiesResponse,
    SubscriptionSetupResponse,
)

router = APIRouter(prefix="/ngsi-ld", tags=["ngsi-ld"])
logger = logging.getLogger(__name__)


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
    for entity in entities:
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
        await record_entity_observation(session, entity, source="notification")
        stored += 1

    return NotificationIngestResponse(received=len(entities), stored=stored)


@router.get("/entities")
async def list_entities(
    type: str | None = None,
    limit: int = 20,
    _: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    _require_broker()
    try:
        return await query_entities(EntityQuery(type=type, limit=limit))
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc


@router.post("/seed", response_model=SeedEntitiesResponse)
async def seed_entities(_: User = Depends(get_current_user)) -> SeedEntitiesResponse:
    _require_broker()
    try:
        count = await seed_demo_entities()
        return SeedEntitiesResponse(
            seeded=count,
            entity_ids=[entity["id"] for entity in geotwin_demo_entities()],
        )
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc


@router.post("/subscriptions", response_model=SubscriptionSetupResponse)
async def setup_subscriptions(
    _: User = Depends(get_current_user),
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


@router.get("/historization", response_model=HistorizationStatusResponse)
async def read_historization_status(
    _: User = Depends(get_current_user),
) -> HistorizationStatusResponse:
    status_map = historization_status()
    return HistorizationStatusResponse(**status_map)


@router.get("/history", response_model=ObservationHistoryResponse)
async def read_observation_history(
    entity_type: str | None = None,
    limit: int = 20,
    session: AsyncSession = Depends(get_async_session),
    _: User = Depends(get_current_user),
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


@router.post("/flow-test", response_model=FlowTestResponse)
async def run_flow_test(
    session: AsyncSession = Depends(get_async_session),
    _: User = Depends(get_current_user),
) -> FlowTestResponse:
    report = await run_data_flow_test(session)
    return FlowTestResponse.from_report(report)
