"""Transform nodes — validate vulnerable facility PointOfInterest entities."""

from __future__ import annotations

from typing import Any

from broker.context import ENTITY_TYPE_POINT_OF_INTEREST


def transform_vulnerable_facility(entity: dict[str, Any]) -> dict[str, Any]:
    """Bonobo transform node: ensure POI entities are ready for Scorpio load."""
    if entity.get("type") != ENTITY_TYPE_POINT_OF_INTEREST:
        raise TypeError(f"Expected PointOfInterest, got {entity.get('type')!r}")
    if entity.get("vulnerabilityScore") is None:
        raise ValueError(f"Missing vulnerabilityScore on {entity.get('id')!r}")
    return entity
