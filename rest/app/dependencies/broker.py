"""Re-export Scorpio NGSI-LD broker helpers for FastAPI routes."""

from broker import (
    broker_http_exception,
    broker_is_configured,
    create_entity,
    create_subscription,
    delete_entity,
    delete_subscription,
    get_entity,
    ping_broker,
    query_entities,
    query_subscriptions,
    update_entity_attributes,
    upsert_entity,
)
from broker.exceptions import BrokerError

__all__ = [
    "BrokerError",
    "broker_http_exception",
    "broker_is_configured",
    "create_entity",
    "create_subscription",
    "delete_entity",
    "delete_subscription",
    "get_entity",
    "ping_broker",
    "query_entities",
    "query_subscriptions",
    "update_entity_attributes",
    "upsert_entity",
]
