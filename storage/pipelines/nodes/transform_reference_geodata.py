"""Transform reference geodata bundles for PostGIS load."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pipelines.nodes.extract_reference_geodata import ReferenceExtractBundle


@dataclass(frozen=True)
class ReferenceLoadPayload:
    kind: str
    pilot_region: str
    records: list[dict[str, Any]]
    valid: bool
    errors: list[str]


def transform_reference_geodata(bundle: ReferenceExtractBundle) -> ReferenceLoadPayload:
    if not bundle.features:
        return ReferenceLoadPayload(
            kind=bundle.kind,
            pilot_region=bundle.pilot_region,
            records=[],
            valid=True,
            errors=[],
        )
    return ReferenceLoadPayload(
        kind=bundle.kind,
        pilot_region=bundle.pilot_region,
        records=bundle.features,
        valid=True,
        errors=[],
    )
