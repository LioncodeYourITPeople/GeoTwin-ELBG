"""Persist NGSI-LD observations to TimescaleDB."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.ngsi_history import NgsiObservationHistory


def _parse_observed_at(entity: dict[str, Any]) -> datetime:
    date_observed = entity.get("dateObserved")
    if isinstance(date_observed, dict):
        value = date_observed.get("value")
        if isinstance(value, str):
            normalized = value.replace("Z", "+00:00")
            try:
                return datetime.fromisoformat(normalized)
            except ValueError:
                pass
    return datetime.now(UTC)


def _entity_id(entity: dict[str, Any]) -> str:
    entity_id = entity.get("id")
    if not isinstance(entity_id, str):
        raise ValueError("NGSI-LD entity is missing id")
    return entity_id


def _entity_type(entity: dict[str, Any]) -> str:
    entity_type = entity.get("type")
    if not isinstance(entity_type, str):
        raise ValueError("NGSI-LD entity is missing type")
    return entity_type


async def record_entity_observation(
    session: AsyncSession,
    entity: dict[str, Any],
    *,
    source: str = "notification",
) -> NgsiObservationHistory:
    row = NgsiObservationHistory(
        entity_id=_entity_id(entity),
        entity_type=_entity_type(entity),
        observed_at=_parse_observed_at(entity),
        payload=entity,
        source=source,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def count_observations_by_entity_type(
    session: AsyncSession,
) -> dict[str, int]:
    query = (
        select(
            NgsiObservationHistory.entity_type,
            func.count(NgsiObservationHistory.id),
        )
        .group_by(NgsiObservationHistory.entity_type)
        .order_by(NgsiObservationHistory.entity_type)
    )
    result = await session.execute(query)
    return {entity_type: count for entity_type, count in result.all()}


async def list_recent_observations(
    session: AsyncSession,
    *,
    entity_type: str | None = None,
    limit: int = 20,
) -> list[NgsiObservationHistory]:
    query = (
        select(NgsiObservationHistory)
        .order_by(NgsiObservationHistory.observed_at.desc())
        .limit(limit)
    )
    if entity_type:
        query = query.where(NgsiObservationHistory.entity_type == entity_type)
    result = await session.execute(query)
    return list(result.scalars().all())


async def count_observations_since(
    session: AsyncSession,
    since: datetime,
    *,
    entity_id: str | None = None,
) -> int:
    query = select(NgsiObservationHistory).where(
        NgsiObservationHistory.created_at >= since,
    )
    if entity_id:
        query = query.where(NgsiObservationHistory.entity_id == entity_id)
    result = await session.execute(query)
    return len(list(result.scalars().all()))


def historization_status() -> dict[str, str]:
    return {
        "timescale": "ok",
        "postgis": "ok",
    }
