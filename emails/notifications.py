"""Map GeoTwin in-app notifications to portable email deliveries."""

from __future__ import annotations

from typing import Any, Protocol, Sequence

from .keycloak import build_keycloak_audience
from vendor.messaging.delivery import schedule_delivery
from vendor.messaging.types import EmailDeliveryRequest


class _NotificationLike(Protocol):
    notification_id: str
    notification_type: str
    title: str
    body: str
    recipient_sub: str | None
    recipient_role: str | None
    pilot_case: str | None
    proposal_id: str | None


def notification_to_delivery_request(notification: _NotificationLike) -> EmailDeliveryRequest:
    context: dict[str, Any] = {}
    if notification.pilot_case:
        context["scope_label"] = notification.pilot_case
    if notification.proposal_id:
        context["action_path"] = f"proposals/{notification.proposal_id}"
    return EmailDeliveryRequest(
        delivery_id=str(notification.notification_id),
        category=str(notification.notification_type),
        subject=str(notification.title),
        body=str(notification.body or ""),
        audience=build_keycloak_audience(
            recipient_sub=notification.recipient_sub,
            recipient_role=notification.recipient_role,
            realm_hint=notification.pilot_case,
        ),
        context=context,
    )


def schedule_notification_emails(
    notifications: Sequence[_NotificationLike],
) -> None:
    if not notifications:
        return
    for notification in notifications:
        schedule_delivery(notification_to_delivery_request(notification))