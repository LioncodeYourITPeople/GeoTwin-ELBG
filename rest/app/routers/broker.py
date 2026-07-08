"""Full Scorpio NGSI-LD entity and subscription CRUD."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from broker.exceptions import BrokerError
from broker.fastapi import broker_http_exception
from broker.schemas import EntityQuery, SubscriptionQuery
from broker.service import (
    broker_is_configured,
    create_entity,
    create_subscription,
    delete_entity,
    delete_subscription,
    get_entity,
    query_entities,
    query_subscriptions,
    update_entity_attributes,
    upsert_entity,
)
from sharing.access import can_access_entity

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAdmin, RequireAuthenticated, RequireOperator

router = APIRouter(prefix="/ngsi-ld", tags=["ngsi-ld"])


def _require_broker() -> None:
    if not broker_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scorpio broker integration is disabled",
        )


@router.get("/entities")
async def list_entities(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    type: str | None = None,
    id: str | None = None,
    attrs: str | None = None,
    q: str | None = None,
    limit: int | None = Query(default=20, ge=1),
    offset: int | None = Query(default=None, ge=0),
    geometry: str | None = None,
    georel: str | None = None,
    coordinates: str | None = None,
    geoproperty: str | None = None,
    timerel: str | None = None,
    timeAt: str | None = None,
    endTimeAt: str | None = None,
) -> list[dict[str, Any]]:
    _require_broker()
    query = EntityQuery(
        type=type,
        id=id,
        attrs=attrs,
        q=q,
        limit=limit,
        offset=offset,
        geometry=geometry,
        georel=georel,
        coordinates=coordinates,
        geoproperty=geoproperty,
        timerel=timerel,
        timeAt=timeAt,
        endTimeAt=endTimeAt,
    )
    try:
        entities = await query_entities(query)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
    filtered: list[dict[str, Any]] = []
    for entity in entities:
        decision = await can_access_entity(session, user, entity)
        if decision.allowed:
            filtered.append(entity)
    return filtered


@router.get("/entities/{entity_id:path}")
async def read_entity(
    entity_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    type: str | None = None,
) -> dict[str, Any]:
    _require_broker()
    try:
        entity = await get_entity(entity_id, entity_type=type)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
    decision = await can_access_entity(session, user, entity)
    if not decision.allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=decision.reason)
    return entity


@router.post("/entities", status_code=status.HTTP_201_CREATED)
async def create_entity_route(
    entity: dict[str, Any],
    _user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, str]:
    _require_broker()
    try:
        await create_entity(entity)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
    return {"status": "created", "id": str(entity.get("id", ""))}


@router.post("/entities/upsert")
async def upsert_entity_route(
    entity: dict[str, Any],
    _user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, str]:
    _require_broker()
    try:
        await upsert_entity(entity)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
    return {"status": "upserted", "id": str(entity.get("id", ""))}


@router.patch("/entities/{entity_id:path}/attrs")
async def patch_entity_attributes(
    entity_id: str,
    attributes: dict[str, Any],
    _user: Annotated[User, Depends(RequireOperator)],
    type: str | None = None,
) -> dict[str, str]:
    _require_broker()
    try:
        await update_entity_attributes(entity_id, attributes, entity_type=type)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
    return {"status": "updated", "id": entity_id}


@router.delete("/entities/{entity_id:path}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_entity(
    entity_id: str,
    _user: Annotated[User, Depends(RequireAdmin)],
    type: str | None = None,
) -> None:
    _require_broker()
    try:
        await delete_entity(entity_id, entity_type=type)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc


@router.get("/subscriptions")
async def list_subscriptions(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    limit: int | None = Query(default=20, ge=1),
    offset: int | None = Query(default=None, ge=0),
) -> list[dict[str, Any]]:
    _require_broker()
    try:
        return await query_subscriptions(SubscriptionQuery(limit=limit, offset=offset))
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc


@router.post("/subscriptions", status_code=status.HTTP_201_CREATED)
async def create_subscription_route(
    subscription: dict[str, Any],
    _user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, str | None]:
    _require_broker()
    try:
        subscription_id = await create_subscription(subscription)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
    return {"status": "created", "id": subscription_id}


@router.delete("/subscriptions/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_subscription(
    subscription_id: str,
    _user: Annotated[User, Depends(RequireAdmin)],
) -> None:
    _require_broker()
    try:
        await delete_subscription(subscription_id)
    except BrokerError as exc:
        raise broker_http_exception(exc) from exc
