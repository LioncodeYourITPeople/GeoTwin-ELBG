"""Sync Scorpio NGSI-LD entity locations into PostGIS for WFS publication."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from broker.schemas import EntityQuery
from broker.service import broker_is_configured, query_entities
from broker.ngsi_attrs import infer_pilot_case, ngsi_property_value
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
        value = ngsi_property_value(entity, "location")
    if isinstance(value, dict) and value.get("type") == "Point":
        coords = value.get("coordinates")
        if isinstance(coords, list) and len(coords) >= 2:
            return float(coords[0]), float(coords[1])
    if isinstance(value, dict):
        coords = value.get("coordinates")
        if isinstance(coords, list) and len(coords) >= 2:
            return float(coords[0]), float(coords[1])
    return None


def _pilot_region_for_point(longitude: float, latitude: float) -> str | None:
    for region in PILOT_REGIONS:
        bbox = region.bbox
        if bbox.west <= longitude <= bbox.east and bbox.south <= latitude <= bbox.north:
            return region.region_id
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


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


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
                    pilot_region=infer_pilot_case(entity)
                    or _pilot_region_for_point(longitude, latitude),
                    longitude=longitude,
                    latitude=latitude,
                    vulnerability_score=_optional_float(
                        ngsi_property_value(
                            entity,
                            "vulnerabilityScore",
                            entity_type=entity_type,
                        ),
                    ),
                    pm25=_optional_float(
                        ngsi_property_value(entity, "pm25", entity_type=entity_type),
                    ),
                    no2=_optional_float(
                        ngsi_property_value(entity, "no2", entity_type=entity_type),
                    ),
                    pm10=_optional_float(
                        ngsi_property_value(entity, "pm10", entity_type=entity_type),
                    ),
                    o3=_optional_float(
                        ngsi_property_value(entity, "o3", entity_type=entity_type),
                    ),
                    observed_at=_parse_observed_at(
                        ngsi_property_value(entity, "dateObserved", entity_type=entity_type),
                    ),
                    properties={
                        "name": _optional_str(
                            ngsi_property_value(entity, "name", entity_type=entity_type),
                        ),
                    },
                ),
            )

    if not records:
        return ScorpioSyncResult(count=0, valid=True, errors=[])

    count = await upsert_scorpio_locations(session, records)
    return ScorpioSyncResult(count=count, valid=True, errors=[])


def sync_scorpio_locations() -> ScorpioSyncResult:
    """Bonobo node: fetch Scorpio entities and upsert PostGIS locations."""
    return run_pipeline_async(_sync_entities)
