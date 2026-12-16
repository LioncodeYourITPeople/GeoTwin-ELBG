"""Upsert reference vector features and Scorpio locations into PostGIS."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from geoalchemy2.shape import from_shape
from shapely.geometry import MultiLineString, MultiPolygon, Point, shape
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.geospatial_publication import (
    ReferenceAdminBoundary,
    ReferenceLanduse,
    ReferenceOsmRoad,
    ScorpioLocation,
)


@dataclass(frozen=True)
class VectorFeatureRecord:
    pilot_region: str
    source: str
    source_id: str
    geometry: dict[str, Any]
    properties: dict[str, Any]
    landuse_class: str | None = None
    admin_level: str | None = None
    name: str | None = None


@dataclass(frozen=True)
class ScorpioLocationRecord:
    entity_id: str
    entity_type: str
    pilot_region: str | None
    longitude: float
    latitude: float
    vulnerability_score: float | None = None
    pm25: float | None = None
    no2: float | None = None
    pm10: float | None = None
    o3: float | None = None
    observed_at: Any = None
    properties: dict[str, Any] | None = None


def _to_multilinestring(geometry: dict[str, Any]) -> Any:
    geom = shape(geometry)
    if geom.geom_type == "LineString":
        geom = MultiLineString([geom])
    elif geom.geom_type != "MultiLineString":
        geom = MultiLineString([geom])
    return from_shape(geom, srid=4326)


def _to_multipolygon(geometry: dict[str, Any]) -> Any:
    geom = shape(geometry)
    if geom.geom_type == "Polygon":
        geom = MultiPolygon([geom])
    elif geom.geom_type != "MultiPolygon":
        geom = MultiPolygon([geom])
    return from_shape(geom, srid=4326)


def _to_point(longitude: float, latitude: float) -> Any:
    return from_shape(Point(longitude, latitude), srid=4326)


async def replace_reference_osm_roads(
    session: AsyncSession,
    pilot_region: str,
    records: list[VectorFeatureRecord],
) -> int:
    await session.execute(
        delete(ReferenceOsmRoad).where(ReferenceOsmRoad.pilot_region == pilot_region),
    )
    for record in records:
        session.add(
            ReferenceOsmRoad(
                pilot_region=record.pilot_region,
                source=record.source,
                source_id=record.source_id,
                geom=_to_multilinestring(record.geometry),
                properties=record.properties,
            ),
        )
    await session.commit()
    return len(records)


async def replace_reference_landuse(
    session: AsyncSession,
    pilot_region: str,
    records: list[VectorFeatureRecord],
) -> int:
    await session.execute(
        delete(ReferenceLanduse).where(ReferenceLanduse.pilot_region == pilot_region),
    )
    for record in records:
        session.add(
            ReferenceLanduse(
                pilot_region=record.pilot_region,
                source=record.source,
                source_id=record.source_id,
                landuse_class=record.landuse_class,
                geom=_to_multipolygon(record.geometry),
                properties=record.properties,
            ),
        )
    await session.commit()
    return len(records)


async def replace_reference_admin_boundaries(
    session: AsyncSession,
    pilot_region: str,
    records: list[VectorFeatureRecord],
) -> int:
    await session.execute(
        delete(ReferenceAdminBoundary).where(
            ReferenceAdminBoundary.pilot_region == pilot_region,
        ),
    )
    for record in records:
        session.add(
            ReferenceAdminBoundary(
                pilot_region=record.pilot_region,
                source=record.source,
                source_id=record.source_id,
                admin_level=record.admin_level,
                name=record.name,
                geom=_to_multipolygon(record.geometry),
                properties=record.properties,
            ),
        )
    await session.commit()
    return len(records)


async def upsert_scorpio_locations(
    session: AsyncSession,
    records: list[ScorpioLocationRecord],
) -> int:
    if not records:
        return 0

    values = [
        {
            "entity_id": record.entity_id,
            "entity_type": record.entity_type,
            "pilot_region": record.pilot_region,
            "vulnerability_score": record.vulnerability_score,
            "pm25": record.pm25,
            "no2": record.no2,
            "pm10": record.pm10,
            "o3": record.o3,
            "observed_at": record.observed_at,
            "geom": _to_point(record.longitude, record.latitude),
            "properties": record.properties or {},
        }
        for record in records
    ]
    stmt = insert(ScorpioLocation).values(values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[ScorpioLocation.entity_id],
        set_={
            "entity_type": stmt.excluded.entity_type,
            "pilot_region": stmt.excluded.pilot_region,
            "vulnerability_score": stmt.excluded.vulnerability_score,
            "pm25": stmt.excluded.pm25,
            "no2": stmt.excluded.no2,
            "pm10": stmt.excluded.pm10,
            "o3": stmt.excluded.o3,
            "observed_at": stmt.excluded.observed_at,
            "geom": stmt.excluded.geom,
            "properties": stmt.excluded.properties,
            "updated_at": func.now(),
        },
    )
    await session.execute(stmt)
    await session.commit()
    return len(records)


async def scorpio_summary_by_pilot_region(
    session: AsyncSession,
    *,
    pilot_regions: tuple[str, ...] | None = None,
) -> dict[str, dict[str, float | int | None]]:
    query = (
        select(
            ScorpioLocation.pilot_region,
            func.count(ScorpioLocation.id).label("entities"),
            func.avg(ScorpioLocation.pm25).label("pm25_avg"),
            func.avg(ScorpioLocation.no2).label("no2_avg"),
            func.avg(ScorpioLocation.pm10).label("pm10_avg"),
            func.avg(ScorpioLocation.o3).label("o3_avg"),
            func.avg(ScorpioLocation.vulnerability_score).label("vulnerability_avg"),
        )
        .where(ScorpioLocation.pilot_region.is_not(None))
        .group_by(ScorpioLocation.pilot_region)
    )
    if pilot_regions:
        query = query.where(ScorpioLocation.pilot_region.in_(pilot_regions))

    result = await session.execute(query)
    summary: dict[str, dict[str, float | int | None]] = {}
    for row in result.all():
        if not row.pilot_region:
            continue
        summary[row.pilot_region] = {
            "entities": int(row.entities or 0),
            "pm25_avg": float(row.pm25_avg) if row.pm25_avg is not None else None,
            "no2_avg": float(row.no2_avg) if row.no2_avg is not None else None,
            "pm10_avg": float(row.pm10_avg) if row.pm10_avg is not None else None,
            "o3_avg": float(row.o3_avg) if row.o3_avg is not None else None,
            "vulnerability_avg": (
                float(row.vulnerability_avg) if row.vulnerability_avg is not None else None
            ),
        }
    return summary
