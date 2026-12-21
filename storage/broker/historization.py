"""Persist NGSI-LD observations to TimescaleDB."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Float, cast, func, select
from sqlalchemy.dialects.postgresql import insert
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
    from broker.entity_utils import infer_entity_type

    entity_type = infer_entity_type(entity)
    if not entity_type:
        raise ValueError("NGSI-LD entity is missing type")
    return entity_type


async def record_entity_observation(
    session: AsyncSession,
    entity: dict[str, Any],
    *,
    source: str = "notification",
    replace_existing: bool = False,
) -> NgsiObservationHistory | None:
    """Insert an observation row for ``(entity_id, observed_at)``.

    When ``replace_existing`` is False (default), conflicting rows are skipped
    (idempotent notifications / first-write wins). When True, the payload and
    source are updated in place so historical backfills can refresh corrected
    values.

    Returns the inserted/updated row, or ``None`` when a conflict was skipped.
    """
    entity_type = _entity_type(entity)
    payload = entity if isinstance(entity.get("type"), str) else {**entity, "type": entity_type}
    values = dict(
        entity_id=_entity_id(entity),
        entity_type=entity_type,
        observed_at=_parse_observed_at(entity),
        payload=payload,
        source=source,
    )
    stmt = insert(NgsiObservationHistory).values(**values)
    if replace_existing:
        stmt = stmt.on_conflict_do_update(
            index_elements=["entity_id", "observed_at"],
            set_={
                "entity_type": stmt.excluded.entity_type,
                "payload": stmt.excluded.payload,
                "source": stmt.excluded.source,
            },
        )
    else:
        stmt = stmt.on_conflict_do_nothing(
            index_elements=["entity_id", "observed_at"],
        )
    stmt = stmt.returning(NgsiObservationHistory)
    result = await session.execute(stmt)
    row = result.scalar_one_or_none()
    await session.commit()
    return row


async def count_observations_by_entity_type(
    session: AsyncSession,
    *,
    pilot_cases: tuple[str, ...] | None = None,
) -> dict[str, int]:
    query = (
        select(
            NgsiObservationHistory.entity_type,
            func.count(NgsiObservationHistory.id),
        )
        .group_by(NgsiObservationHistory.entity_type)
        .order_by(NgsiObservationHistory.entity_type)
    )
    if pilot_cases:
        pilot_case = NgsiObservationHistory.payload["pilotCase"]["value"].as_string()
        query = query.where(pilot_case.in_(pilot_cases))
    result = await session.execute(query)
    return {entity_type: count for entity_type, count in result.all()}


def _apply_observation_filters(
    query,
    *,
    entity_type: str | None,
    pilot_cases: tuple[str, ...] | None,
    since: datetime | None,
    until: datetime | None,
):
    if entity_type:
        query = query.where(NgsiObservationHistory.entity_type == entity_type)
    if pilot_cases:
        pilot_case = NgsiObservationHistory.payload["pilotCase"]["value"].as_string()
        query = query.where(pilot_case.in_(pilot_cases))
    if since is not None:
        query = query.where(NgsiObservationHistory.observed_at >= since)
    if until is not None:
        query = query.where(NgsiObservationHistory.observed_at <= until)
    return query


async def list_latest_entity_payloads(
    session: AsyncSession,
    *,
    entity_type: str,
    source: str | None = None,
    entity_id_contains: str | None = None,
    pilot_cases: tuple[str, ...] | None = None,
    limit: int = 500,
) -> list[dict[str, Any]]:
    """Latest historized payload per entity (PostgreSQL DISTINCT ON entity_id)."""
    query = select(NgsiObservationHistory).where(
        NgsiObservationHistory.entity_type == entity_type,
    )
    if source:
        query = query.where(NgsiObservationHistory.source == source)
    if entity_id_contains:
        query = query.where(
            NgsiObservationHistory.entity_id.contains(entity_id_contains),
        )
    if pilot_cases:
        pilot_case = NgsiObservationHistory.payload["pilotCase"]["value"].as_string()
        query = query.where(pilot_case.in_(pilot_cases))
    query = (
        query.distinct(NgsiObservationHistory.entity_id)
        .order_by(
            NgsiObservationHistory.entity_id,
            NgsiObservationHistory.observed_at.desc(),
        )
        .limit(max(1, min(limit, 1000)))
    )
    result = await session.execute(query)
    payloads: list[dict[str, Any]] = []
    for row in result.scalars():
        if isinstance(row.payload, dict):
            payloads.append(row.payload)
    return payloads


async def list_observations(
    session: AsyncSession,
    *,
    entity_type: str | None = None,
    pilot_cases: tuple[str, ...] | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[NgsiObservationHistory]:
    query = select(NgsiObservationHistory).order_by(
        NgsiObservationHistory.observed_at.desc(),
        NgsiObservationHistory.id.desc(),
    )
    query = _apply_observation_filters(
        query,
        entity_type=entity_type,
        pilot_cases=pilot_cases,
        since=since,
        until=until,
    )
    query = query.limit(max(1, min(limit, 200))).offset(max(0, offset))
    result = await session.execute(query)
    return list(result.scalars().all())


async def count_observations(
    session: AsyncSession,
    *,
    entity_type: str | None = None,
    pilot_cases: tuple[str, ...] | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> int:
    query = select(func.count(NgsiObservationHistory.id))
    query = _apply_observation_filters(
        query,
        entity_type=entity_type,
        pilot_cases=pilot_cases,
        since=since,
        until=until,
    )
    result = await session.execute(query)
    return int(result.scalar_one() or 0)


async def latest_observation_at(
    session: AsyncSession,
    *,
    entity_type: str | None = None,
    pilot_cases: tuple[str, ...] | None = None,
) -> datetime | None:
    query = select(func.max(NgsiObservationHistory.observed_at))
    query = _apply_observation_filters(
        query,
        entity_type=entity_type,
        pilot_cases=pilot_cases,
        since=None,
        until=None,
    )
    result = await session.execute(query)
    value = result.scalar_one()
    return value if isinstance(value, datetime) else None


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


async def list_distinct_observation_times(
    session: AsyncSession,
    *,
    entity_type: str,
    pilot_cases: tuple[str, ...] | None,
    since: datetime,
    until: datetime,
) -> list[datetime]:
    """Distinct ``observed_at`` values in a range (for slot-level coverage)."""
    query = (
        select(NgsiObservationHistory.observed_at)
        .where(NgsiObservationHistory.entity_type == entity_type)
        .where(NgsiObservationHistory.observed_at >= since)
        .where(NgsiObservationHistory.observed_at <= until)
        .distinct()
        .order_by(NgsiObservationHistory.observed_at)
    )
    if pilot_cases:
        pilot_case = NgsiObservationHistory.payload["pilotCase"]["value"].as_string()
        query = query.where(pilot_case.in_(pilot_cases))
    result = await session.execute(query)
    return [row for row in result.scalars().all() if isinstance(row, datetime)]


async def count_observations_by_day(
    session: AsyncSession,
    *,
    days: int = 14,
    pilot_cases: tuple[str, ...] | None = None,
) -> dict[str, int]:
    """Count historized observations grouped by calendar day (UTC)."""
    since = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    since = since - timedelta(days=days - 1)

    day_bucket = func.date_trunc("day", NgsiObservationHistory.observed_at)
    query = (
        select(
            day_bucket.label("day"),
            func.count(NgsiObservationHistory.id).label("observation_count"),
        )
        .where(NgsiObservationHistory.observed_at >= since)
        .group_by(day_bucket)
        .order_by(day_bucket)
    )
    if pilot_cases:
        pilot_case = NgsiObservationHistory.payload["pilotCase"]["value"].as_string()
        query = query.where(pilot_case.in_(pilot_cases))

    result = await session.execute(query)
    return {
        row.day.strftime("%Y-%m-%d"): int(row.observation_count or 0)
        for row in result.all()
        if row.day is not None
    }


async def count_observations_by_day_and_pilot(
    session: AsyncSession,
    *,
    days: int = 14,
    pilot_cases: tuple[str, ...],
) -> dict[str, dict[str, int]]:
    """Count observations per day per pilot case."""
    since = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    since = since - timedelta(days=days - 1)

    pilot_case = NgsiObservationHistory.payload["pilotCase"]["value"].as_string()
    day_bucket = func.date_trunc("day", NgsiObservationHistory.observed_at)
    query = (
        select(
            day_bucket.label("day"),
            pilot_case.label("pilot_case"),
            func.count(NgsiObservationHistory.id).label("observation_count"),
        )
        .where(NgsiObservationHistory.observed_at >= since)
        .where(pilot_case.in_(pilot_cases))
        .group_by(day_bucket, pilot_case)
        .order_by(day_bucket, pilot_case)
    )
    result = await session.execute(query)
    counts: dict[str, dict[str, int]] = {case: {} for case in pilot_cases}
    for row in result.all():
        if row.day is None or not row.pilot_case:
            continue
        day_key = row.day.strftime("%Y-%m-%d")
        counts.setdefault(row.pilot_case, {})[day_key] = int(row.observation_count or 0)
    return counts


async def air_quality_kpis_by_pilot(
    session: AsyncSession,
    *,
    pilot_cases: tuple[str, ...],
    days: int = 30,
) -> dict[str, dict[str, float | int | None]]:
    """Average and max pollutant readings per pilot case."""
    since = datetime.now(UTC) - timedelta(days=days)
    pilot_case = NgsiObservationHistory.payload["pilotCase"]["value"].as_string()
    pm25 = cast(NgsiObservationHistory.payload["pm25"]["value"].as_string(), Float)
    no2 = cast(NgsiObservationHistory.payload["no2"]["value"].as_string(), Float)
    pm10 = cast(NgsiObservationHistory.payload["pm10"]["value"].as_string(), Float)
    o3 = cast(NgsiObservationHistory.payload["o3"]["value"].as_string(), Float)

    query = (
        select(
            pilot_case.label("pilot_case"),
            func.avg(pm25).label("pm25_avg"),
            func.max(pm25).label("pm25_max"),
            func.avg(no2).label("no2_avg"),
            func.max(no2).label("no2_max"),
            func.avg(pm10).label("pm10_avg"),
            func.max(pm10).label("pm10_max"),
            func.avg(o3).label("o3_avg"),
            func.max(o3).label("o3_max"),
            func.count(NgsiObservationHistory.id).label("observations"),
        )
        .where(NgsiObservationHistory.entity_type == "AirQualityObserved")
        .where(NgsiObservationHistory.observed_at >= since)
        .where(pilot_case.in_(pilot_cases))
        .group_by(pilot_case)
    )
    result = await session.execute(query)
    kpis: dict[str, dict[str, float | int | None]] = {}
    for row in result.all():
        if not row.pilot_case:
            continue
        kpis[row.pilot_case] = {
            "pm25_avg": float(row.pm25_avg) if row.pm25_avg is not None else None,
            "pm25_max": float(row.pm25_max) if row.pm25_max is not None else None,
            "no2_avg": float(row.no2_avg) if row.no2_avg is not None else None,
            "no2_max": float(row.no2_max) if row.no2_max is not None else None,
            "pm10_avg": float(row.pm10_avg) if row.pm10_avg is not None else None,
            "pm10_max": float(row.pm10_max) if row.pm10_max is not None else None,
            "o3_avg": float(row.o3_avg) if row.o3_avg is not None else None,
            "o3_max": float(row.o3_max) if row.o3_max is not None else None,
            "observations": int(row.observations or 0),
        }
    return kpis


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
