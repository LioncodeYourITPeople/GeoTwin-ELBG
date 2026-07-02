"""Extract vulnerable facility PointOfInterest entities for the pilot."""

from __future__ import annotations

from typing import Any

from broker.context import ENTITY_TYPE_POINT_OF_INTEREST
from broker.smart_models import geotwin_demo_entities


def extract_vulnerable_facilities() -> dict[str, Any]:
    """Bonobo extract node: schools, hospitals, and other scored facilities."""
    for entity in geotwin_demo_entities():
        if entity.get("type") != ENTITY_TYPE_POINT_OF_INTEREST:
            continue
        if entity.get("vulnerabilityScore") is None:
            continue
        yield entity
