"""NGSI-LD entity normalization helpers."""

from typing import Any

from broker.context import FIWARE_ATTRIBUTE_TERMS, FIWARE_DATA_MODEL
from broker.extensions import GEOTWIN_TERMS

# Shared FIWARE attributes used across environment entity types.
_COMMON_FIWARE_TERMS: dict[str, str] = {
    "location": f"{FIWARE_DATA_MODEL}location",
    "dateObserved": f"{FIWARE_DATA_MODEL}dateObserved",
}


def _compact_type_name(raw: str) -> str:
    """Normalize expanded JSON-LD type URIs to a Smart Data Model type name."""
    value = raw.strip()
    if "#" in value:
        value = value.rsplit("#", 1)[-1]
    if "/" in value:
        value = value.rsplit("/", 1)[-1]
    return value


def infer_entity_type(entity: dict[str, Any]) -> str | None:
    """Resolve entity type from ``type``, ``@type``, or NGSI-LD URN id.

    Scorpio subscriptions often notify with partial entities that omit ``type``.
    """
    raw = entity.get("type")
    if raw is None:
        raw = entity.get("@type")
    if isinstance(raw, list):
        raw = next((item for item in raw if isinstance(item, str) and item.strip()), None)
    if isinstance(raw, str) and raw.strip():
        return _compact_type_name(raw)

    entity_id = entity.get("id")
    if isinstance(entity_id, str) and entity_id.startswith("urn:ngsi-ld:"):
        parts = entity_id.split(":")
        # urn:ngsi-ld:<Type>:...
        if len(parts) >= 3 and parts[2]:
            return parts[2]
    return None


def ensure_entity_type(entity: dict[str, Any]) -> dict[str, Any]:
    """Return entity with compact ``type`` set when it can be inferred."""
    existing = entity.get("type")
    if isinstance(existing, str) and existing.strip():
        return entity
    inferred = infer_entity_type(entity)
    if inferred is None:
        return entity
    out = dict(entity)
    out["type"] = inferred
    return out


def _expanded_term_map(entity_type: str) -> dict[str, str]:
    """Map expanded JSON-LD URIs to compact attribute names."""
    uri_to_name: dict[str, str] = {}
    for name, uri in GEOTWIN_TERMS.items():
        uri_to_name[uri] = name
    for name, uri in _COMMON_FIWARE_TERMS.items():
        uri_to_name[uri] = name
    for name, uri in FIWARE_ATTRIBUTE_TERMS.get(entity_type, {}).items():
        uri_to_name[uri] = name
    return uri_to_name


def compact_entity(entity: dict[str, Any]) -> dict[str, Any]:
    """Normalize expanded NGSI-LD attribute keys to compact Smart Data Model terms."""
    entity = ensure_entity_type(entity)
    entity_type = entity.get("type")
    if not isinstance(entity_type, str):
        return entity

    uri_to_name = _expanded_term_map(entity_type)
    if not uri_to_name:
        return entity

    compacted: dict[str, Any] = {}
    for key, value in entity.items():
        compacted[uri_to_name.get(key, key)] = value
    return compacted
