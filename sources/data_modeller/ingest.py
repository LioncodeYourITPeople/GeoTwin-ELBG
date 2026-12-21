"""Ingest Data Modeller synthetic samples into Scorpio."""

from __future__ import annotations

from dataclasses import dataclass, field

from broker.exceptions import BrokerConflictError
from broker.service import upsert_entity
from sources.data_modeller.client import DataModellerClient
from sources.data_modeller.config import GEOTWIN_DM_REFERENCE_NAMES
from sources.data_modeller.ngsi_mapper import map_sections_to_entities
from sources.exceptions import SourceNotConfiguredError, SourceOperationError

MAX_RECORDS_PER_SCHEMA = 20
MIN_RECORDS_PER_SCHEMA = 1


@dataclass
class SyntheticSeedResult:
    seeded: int = 0
    entity_ids: list[str] = field(default_factory=list)
    skipped: int = 0
    warnings: list[str] = field(default_factory=list)


def _clamp_records(count: int) -> int:
    return max(MIN_RECORDS_PER_SCHEMA, min(MAX_RECORDS_PER_SCHEMA, count))


async def seed_synthetic_from_data_modeller(
    *,
    reference_names: list[str] | None = None,
    records_per_schema: int = 2,
    pilot_case: str | None = None,
) -> SyntheticSeedResult:
    refs = tuple(reference_names or GEOTWIN_DM_REFERENCE_NAMES)
    unknown = [r for r in refs if r not in GEOTWIN_DM_REFERENCE_NAMES]
    if unknown:
        raise SourceOperationError(f"Unknown reference_names: {', '.join(unknown)}")

    try:
        client = DataModellerClient()
    except SourceNotConfiguredError as exc:
        raise SourceNotConfiguredError(str(exc)) from exc

    if not await client.ping_live():
        raise SourceOperationError("Data Modeller API is not reachable")

    token = await client.fetch_access_token()
    record_count = _clamp_records(records_per_schema)
    result = SyntheticSeedResult()

    for ref in refs:
        schema_id = await client.resolve_schema_id(ref, token=token)
        if not schema_id:
            result.warnings.append(
                f"{ref}: schema not found in Data Modeller (run make data-modeller.seed)",
            )
            result.skipped += record_count
            continue
        try:
            sections = await client.generate_records(
                schema_id,
                record_count,
                token=token,
            )
        except SourceOperationError as exc:
            result.warnings.append(f"{ref}: {exc}")
            result.skipped += record_count
            continue

        entities, map_warnings = map_sections_to_entities(
            ref,
            sections,
            pilot_case=pilot_case,
        )
        result.warnings.extend(map_warnings)

        for entity in entities:
            try:
                await upsert_entity(entity)
            except BrokerConflictError:
                await upsert_entity(entity)
            result.seeded += 1
            result.entity_ids.append(str(entity["id"]))

        shortfall = record_count - len(entities)
        if shortfall > 0:
            result.skipped += shortfall

    return result