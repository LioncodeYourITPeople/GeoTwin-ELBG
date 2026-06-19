"""JSON-LD context helpers for Scorpio NGSI-LD requests."""

from typing import Any

from broker.context import INLINE_NGSI_LD_CONTEXT


def attach_json_ld_context(document: dict[str, Any]) -> dict[str, Any]:
    """Attach inline @context so Scorpio does not need to fetch remote context URLs."""
    if "@context" in document:
        return document
    return {"@context": INLINE_NGSI_LD_CONTEXT, **document}
