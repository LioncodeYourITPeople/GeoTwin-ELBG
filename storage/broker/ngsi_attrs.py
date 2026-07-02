"""Read NGSI-LD entity attributes from Scorpio responses (short or expanded keys)."""

from __future__ import annotations

from typing import Any

from broker.context import FIWARE_ATTRIBUTE_TERMS
from broker.extensions import GEOTWIN_TERMS

_PILOT_ID_HINTS: tuple[tuple[str, str], ...] = (
    ("nestos", "nestos"),
    ("sandanski", "sandanski"),
)


def ngsi_property_value(
    entity: dict[str, Any],
    key: str,
    *,
    entity_type: str | None = None,
) -> Any:
    """Return the scalar value of an NGSI-LD Property (compact or expanded key)."""
    raw = entity.get(key)
    if raw is None and entity_type:
        expanded = FIWARE_ATTRIBUTE_TERMS.get(entity_type, {}).get(key)
        if expanded:
            raw = entity.get(expanded)
    if raw is None:
        expanded = GEOTWIN_TERMS.get(key)
        if expanded:
            raw = entity.get(expanded)

    if isinstance(raw, dict):
        return raw.get("value")
    return raw


def infer_pilot_case(entity: dict[str, Any]) -> str | None:
    entity_type = entity.get("type") if isinstance(entity.get("type"), str) else None
    pilot_value = ngsi_property_value(entity, "pilotCase", entity_type=entity_type)
    if isinstance(pilot_value, str) and pilot_value.strip():
        return pilot_value.strip().lower()

    entity_id = str(entity.get("id", ""))
    local_id = entity_id.rsplit(":", maxsplit=1)[-1].lower()
    for hint, pilot_case in _PILOT_ID_HINTS:
        if hint in local_id:
            return pilot_case
    return None
