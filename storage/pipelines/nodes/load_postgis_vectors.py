"""Load reference vector features into PostGIS."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from db.geospatial_publication import (
    VectorFeatureRecord,
    replace_reference_admin_boundaries,
    replace_reference_landuse,
    replace_reference_osm_roads,
)
from pipelines.async_bridge import run_pipeline_async
from pipelines.nodes.transform_reference_geodata import ReferenceLoadPayload


@dataclass(frozen=True)
class ReferenceLoadResult:
    kind: str
    pilot_region: str
    count: int
    valid: bool
    errors: list[str]


async def _load_payload(session: AsyncSession, payload: ReferenceLoadPayload) -> ReferenceLoadResult:
    if not payload.valid:
        return ReferenceLoadResult(
            kind=payload.kind,
            pilot_region=payload.pilot_region,
            count=0,
            valid=False,
            errors=payload.errors,
        )

    records = [
        VectorFeatureRecord(
            pilot_region=payload.pilot_region,
            source=record.get("properties", {}).get("source", payload.kind),
            source_id=str(record["source_id"]),
            geometry=record["geometry"],
            properties=record.get("properties", {}),
            landuse_class=record.get("landuse_class"),
            admin_level=record.get("admin_level"),
            name=record.get("name"),
        )
        for record in payload.records
    ]

    if payload.kind == "osm_roads":
        count = await replace_reference_osm_roads(session, payload.pilot_region, records)
    elif payload.kind == "landuse":
        count = await replace_reference_landuse(session, payload.pilot_region, records)
    elif payload.kind == "admin_boundaries":
        count = await replace_reference_admin_boundaries(session, payload.pilot_region, records)
    else:
        return ReferenceLoadResult(
            kind=payload.kind,
            pilot_region=payload.pilot_region,
            count=0,
            valid=False,
            errors=[f"Unknown reference kind: {payload.kind}"],
        )

    return ReferenceLoadResult(
        kind=payload.kind,
        pilot_region=payload.pilot_region,
        count=count,
        valid=True,
        errors=[],
    )


def load_reference_geodata(payload: ReferenceLoadPayload) -> ReferenceLoadResult:
    """Bonobo load node: persist reference vectors to PostGIS."""

    async def work(session: AsyncSession) -> ReferenceLoadResult:
        return await _load_payload(session, payload)

    return run_pipeline_async(work)
