"""Sync Scorpio NGSI-LD entity locations into PostGIS for WFS publication."""

from __future__ import annotations

from dataclasses import dataclass

from broker.schemas import EntityQuery
from broker.scorpio_location_sync import entity_to_location_record
from broker.service import broker_is_configured, query_entities
from db.geospatial_publication import upsert_scorpio_locations
from pipelines.async_bridge import run_pipeline_async
from sqlalchemy.ext.asyncio import AsyncSession


ENTITY_TYPES = ("PointOfInterest", "AirQualityObserved")


@dataclass(frozen=True)
class ScorpioSyncResult:
    count: int
    valid: bool
    errors: list[str]


async def _sync_entities(session: AsyncSession) -> ScorpioSyncResult:
    if not broker_is_configured():
        return ScorpioSyncResult(count=0, valid=False, errors=["Scorpio not configured"])

    records = []
    for entity_type in ENTITY_TYPES:
        entities = await query_entities(EntityQuery(type=entity_type, limit=100))
        for entity in entities:
            record = entity_to_location_record(entity)
            if record is not None:
                records.append(record)

    if not records:
        return ScorpioSyncResult(count=0, valid=True, errors=[])

    count = await upsert_scorpio_locations(session, records)
    return ScorpioSyncResult(count=count, valid=True, errors=[])


def sync_scorpio_locations() -> ScorpioSyncResult:
    """Bonobo node: fetch Scorpio entities and upsert PostGIS locations."""
    return run_pipeline_async(_sync_entities)