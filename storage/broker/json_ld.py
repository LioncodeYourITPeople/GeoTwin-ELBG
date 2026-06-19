"""JSON-LD context helpers for Scorpio NGSI-LD requests."""

from typing import Any

from broker.config import get_broker_settings
from broker.context import (
    CONTEXT_BY_ENTITY_TYPE,
    FIWARE_ATTRIBUTE_TERMS,
    GEOTWIN_ENTITY_TYPES,
    INLINE_NGSI_LD_CONTEXT,
)
from broker.extensions import GEOTWIN_TERMS


def compose_context(entity_type: str) -> dict[str, str] | list[Any]:
    """Build per-entity-type @context merging ETSI, FIWARE, and GeoTwin terms."""
    settings = get_broker_settings()
    inline_terms: dict[str, str] = {
        **INLINE_NGSI_LD_CONTEXT,
        **FIWARE_ATTRIBUTE_TERMS.get(entity_type, {}),
        **GEOTWIN_TERMS,
    }

    if settings.use_remote_context and entity_type in CONTEXT_BY_ENTITY_TYPE:
        return [
            CONTEXT_BY_ENTITY_TYPE[entity_type],
            inline_terms,
        ]

    return inline_terms


def attach_json_ld_context(document: dict[str, Any]) -> dict[str, Any]:
    """Attach composed @context so Scorpio does not need remote fetches in local dev."""
    if "@context" in document:
        return document

    entity_type = document.get("type")
    if isinstance(entity_type, str) and entity_type in GEOTWIN_ENTITY_TYPES:
        context = compose_context(entity_type)
    else:
        context = INLINE_NGSI_LD_CONTEXT

    return {"@context": context, **document}
