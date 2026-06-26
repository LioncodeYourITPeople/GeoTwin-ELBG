"""NGSI-LD subscription builders for Scorpio notifications."""

from typing import Any

from broker.context import GEOTWIN_ENTITY_TYPES


def build_entity_subscription(
    entity_type: str,
    callback_url: str,
) -> dict[str, Any]:
    return {
        "type": "Subscription",
        "entities": [{"type": entity_type}],
        "notification": {
            "endpoint": {
                "uri": callback_url,
                "accept": "application/json",
            },
        },
    }


def geotwin_subscription_payloads(callback_url: str) -> list[dict[str, Any]]:
    return [
        build_entity_subscription(entity_type, callback_url)
        for entity_type in GEOTWIN_ENTITY_TYPES
    ]


def build_threshold_subscription(
    callback_url: str,
    *,
    q: str,
    name: str | None = None,
) -> dict[str, Any]:
    """Build a conditional NGSI-LD subscription for threshold-based alerts."""
    subscription: dict[str, Any] = {
        "type": "Subscription",
        "entities": [{"type": "AirQualityObserved"}],
        "q": q,
        "notification": {
            "endpoint": {
                "uri": callback_url,
                "accept": "application/json",
            },
        },
    }
    if name is not None:
        subscription["name"] = name
    return subscription
