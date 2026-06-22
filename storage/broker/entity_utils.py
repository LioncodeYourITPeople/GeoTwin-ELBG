"""NGSI-LD entity normalization helpers."""

from typing import Any

from broker.context import FIWARE_ATTRIBUTE_TERMS, FIWARE_DATA_MODEL
from broker.extensions import GEOTWIN_TERMS

# Shared FIWARE attributes used across environment entity types.
_COMMON_FIWARE_TERMS: dict[str, str] = {
    "location": f"{FIWARE_DATA_MODEL}location",
    "dateObserved": f"{FIWARE_DATA_MODEL}dateObserved",
}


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
