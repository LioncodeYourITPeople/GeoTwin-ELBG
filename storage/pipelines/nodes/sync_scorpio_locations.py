"""Sync Scorpio NGSI-LD entity locations into PostGIS for WFS publication."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from broker.schemas import EntityQuery
from broker.service import broker_is_configured, query_entities
from db.geospatial_publication import ScorpioLocationRecord, upsert_scorpio_locations
from pipelines.async_bridge import run_pipeline_async
from sources.pilot_regions import PILOT_REGIONS
from sqlalchemy.ext.asyncio import AsyncSession


ENTITY_TYPES = ("PointOfInterest", "AirQualityObserved")


@dataclass(frozen=True)
class ScorpioSyncResult:
    count: int
    valid: bool
    errors: list[str]


def _coords_from_entity(entity: dict[str, Any]) -> tuple[float, float] | None:
    location = entity.get("location") or {}
    value = location.get("value") if isinstance(location, dict) else None
    if not isinstance(value, dict):
        return None
    coords = value.get("coordinates")
    if not isinstance(coords, list) or len(coords) < 2:
        return None
    return float(coords[0]), float(coords[1])


def _pilot_region_for_point(longitude: float, latitude: float) -> str | None:
    for region in PILOT_REGIONS:
        bbox = region.bbox
        if bbox.west <= longitude <= bbox.east and bbox.south <= latitude <= bbox.north:
            return region.region_id
    return None


def _property_value(entity: dict[str, Any], name: str) -> Any:
    prop = entity.get(name)
    if isinstance(prop, dict):
        value = prop.get("value")
        if isinstance(value, dict) and "@value" in value:
            return value["@value"]
        return value
    return None


def _parse_observed_at(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        normalized = value.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized)
    return None


async def _sync_entities(session: AsyncSession) -> ScorpioSyncResult:
    if not broker_is_configured():
        return ScorpioSyncResult(count=0, valid=False, errors=["Scorpio not configured"])

    records: list[ScorpioLocationRecord] = []
    for entity_type in ENTITY_TYPES:
        entities = await query_entities(EntityQuery(type=entity_type, limit=100))
        for entity in entities:
            coords = _coords_from_entity(entity)
            if coords is None:
                continue
            longitude, latitude = coords
            entity_id = str(entity.get("id") or "")
            if not entity_id:
                continue
            records.append(
                ScorpioLocationRecord(
                    entity_id=entity_id,
                    entity_type=entity_type,
                    pilot_region=_pilot_region_for_point(longitude, latitude),
                    longitude=longitude,
                    latitude=latitude,
                    vulnerability_score=_property_value(entity, "vulnerabilityScore"),
                    pm25=_property_value(entity, "pm25"),
                    no2=_property_value(entity, "no2"),
                    observed_at=_parse_observed_at(_property_value(entity, "dateObserved")),
                    properties={"name": _property_value(entity, "name")},
                ),
            )

    if not records:
        return ScorpioSyncResult(count=0, valid=True, errors=[])

    count = await upsert_scorpio_locations(session, records)
    return ScorpioSyncResult(count=count, valid=True, errors=[])


def sync_scorpio_locations() -> ScorpioSyncResult:
    """Bonobo node: fetch Scorpio entities and upsert PostGIS locations."""
    return run_pipeline_async(_sync_entities)
