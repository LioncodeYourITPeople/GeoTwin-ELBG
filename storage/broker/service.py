from typing import Any

import httpx

from broker.client import create_http_client
from broker.config import ScorpioSettings, build_json_ld_link_header, get_broker_settings
from broker.context import CONTEXT_BY_ENTITY_TYPE, ENTITY_TYPE_AIR_QUALITY
from broker.retry import with_broker_retry
from broker.exceptions import (
    BrokerConflictError,
    BrokerNotConfiguredError,
    BrokerNotFoundError,
    BrokerOperationError,
)
from broker.json_ld import attach_json_ld_context
from broker.schemas import EntityQuery, SubscriptionQuery


def broker_is_configured(settings: ScorpioSettings | None = None) -> bool:
    return (settings or get_broker_settings()).is_configured


def _require_configured(settings: ScorpioSettings) -> None:
    if not settings.is_configured:
        raise BrokerNotConfiguredError(
            "Scorpio is not configured (set SCORPIO_URL or disable with SCORPIO_ENABLED=false)",
        )


def _response_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            detail = payload.get("title") or payload.get("message") or payload.get("detail")
            if detail:
                return str(detail)
    except ValueError:
        pass
    text = response.text.strip()
    return text or f"HTTP {response.status_code}"


def _raise_for_response(response: httpx.Response) -> None:
    if response.status_code == 404:
        raise BrokerNotFoundError(_response_detail(response))
    if response.status_code == 409:
        raise BrokerConflictError(_response_detail(response))
    if response.status_code >= 400:
        detail = _response_detail(response)
        type_info = ""
        try:
            payload = response.json()
            if isinstance(payload, dict) and payload.get("type"):
                type_info = f" ({payload['type']})"
        except ValueError:
            pass
        raise BrokerOperationError(
            f"Scorpio request failed ({response.status_code}): {detail}{type_info}",
        )


async def _request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    **kwargs: object,
) -> httpx.Response:
    try:
        return await client.request(method, url, **kwargs)
    except httpx.HTTPError as exc:
        raise BrokerOperationError(f"Scorpio request failed: {exc}") from exc


async def ping_broker(settings: ScorpioSettings | None = None) -> None:
    """Verify connectivity to the Scorpio NGSI-LD API."""
    cfg = settings or get_broker_settings()
    _require_configured(cfg)

    async def _ping_once() -> None:
        async with create_http_client(cfg) as client:
            response = await _request(
                client,
                "GET",
                "/entities",
                params={"type": ENTITY_TYPE_AIR_QUALITY, "limit": 1},
            )
        _raise_for_response(response)

    await with_broker_retry(_ping_once, max_attempts=3, base_delay=1.0)


async def query_entities(
    query: EntityQuery | None = None,
    *,
    settings: ScorpioSettings | None = None,
) -> list[dict[str, Any]]:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)
    params = (query or EntityQuery()).to_params()
    headers: dict[str, str] = {}
    if cfg.use_remote_context and query and query.type:
        context_url = CONTEXT_BY_ENTITY_TYPE.get(query.type)
        if context_url:
            headers.update(build_json_ld_link_header(context_url))

    async with create_http_client(cfg) as client:
        response = await _request(client, "GET", "/entities", params=params, headers=headers or None)
    _raise_for_response(response)

    payload = response.json()
    if isinstance(payload, list):
        return payload
    return []


async def get_entity(
    entity_id: str,
    *,
    entity_type: str | None = None,
    settings: ScorpioSettings | None = None,
) -> dict[str, Any]:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)
    params = {"type": entity_type} if entity_type else None

    async with create_http_client(cfg) as client:
        response = await _request(client, "GET", f"/entities/{entity_id}", params=params)
    _raise_for_response(response)
    payload = response.json()
    if not isinstance(payload, dict):
        raise BrokerOperationError("Scorpio returned an unexpected entity payload")
    return payload


async def create_entity(
    entity: dict[str, Any],
    *,
    settings: ScorpioSettings | None = None,
) -> None:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)
    body = attach_json_ld_context(entity)

    async with create_http_client(cfg) as client:
        response = await _request(
            client,
            "POST",
            "/entities",
            json=body,
            headers={"Content-Type": "application/ld+json"},
        )
    _raise_for_response(response)


async def upsert_entity(
    entity: dict[str, Any],
    *,
    settings: ScorpioSettings | None = None,
) -> None:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)
    body = attach_json_ld_context(entity)

    async with create_http_client(cfg) as client:
        response = await _request(
            client,
            "POST",
            "/entityOperations/upsert",
            params={"options": "update"},
            json=[body],
            headers={"Content-Type": "application/ld+json"},
        )
    _raise_for_response(response)


async def update_entity_attributes(
    entity_id: str,
    attributes: dict[str, Any],
    *,
    entity_type: str | None = None,
    settings: ScorpioSettings | None = None,
) -> None:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)
    params = {"type": entity_type} if entity_type else None
    body = attach_json_ld_context(attributes)

    async with create_http_client(cfg) as client:
        response = await _request(
            client,
            "PATCH",
            f"/entities/{entity_id}/attrs",
            params=params,
            json=body,
            headers={"Content-Type": "application/ld+json"},
        )
    _raise_for_response(response)


async def delete_entity(
    entity_id: str,
    *,
    entity_type: str | None = None,
    settings: ScorpioSettings | None = None,
) -> None:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)
    params = {"type": entity_type} if entity_type else None

    async with create_http_client(cfg) as client:
        response = await _request(client, "DELETE", f"/entities/{entity_id}", params=params)
    _raise_for_response(response)


async def create_subscription(
    subscription: dict[str, Any],
    *,
    settings: ScorpioSettings | None = None,
) -> str | None:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)
    body = attach_json_ld_context(subscription)

    async with create_http_client(cfg) as client:
        response = await _request(
            client,
            "POST",
            "/subscriptions",
            json=body,
            headers={"Content-Type": "application/ld+json"},
        )
    _raise_for_response(response)

    location = response.headers.get("Location")
    if location:
        return location.rstrip("/").split("/")[-1]
    return None


async def query_subscriptions(
    query: SubscriptionQuery | None = None,
    *,
    settings: ScorpioSettings | None = None,
) -> list[dict[str, Any]]:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)
    params = (query or SubscriptionQuery()).to_params()

    async with create_http_client(cfg) as client:
        response = await _request(client, "GET", "/subscriptions", params=params)
    _raise_for_response(response)

    payload = response.json()
    if isinstance(payload, list):
        return payload
    return []


async def delete_subscription(
    subscription_id: str,
    *,
    settings: ScorpioSettings | None = None,
) -> None:
    cfg = settings or get_broker_settings()
    _require_configured(cfg)

    async with create_http_client(cfg) as client:
        response = await _request(client, "DELETE", f"/subscriptions/{subscription_id}")
    _raise_for_response(response)
