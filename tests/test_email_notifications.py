"""GeoTwin notification → delivery mapping."""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import patch

from emails.notifications import (
    notification_to_delivery_request,
    schedule_notification_emails,
)


@dataclass
class _N:
    notification_id: str = "n-1"
    notification_type: str = "cross_border_alert"
    title: str = "Alert"
    body: str = "Body"
    recipient_sub: str | None = None
    recipient_role: str | None = "admin"
    pilot_case: str | None = "nestos"
    proposal_id: str | None = None


def test_notification_maps_to_delivery_request() -> None:
    req = notification_to_delivery_request(_N())
    assert req.delivery_id == "n-1"
    assert req.category == "cross_border_alert"
    assert req.audience["kind"] == "geotwin_keycloak"
    assert req.audience["realm_hint"] == "nestos"


def test_schedule_notification_emails() -> None:
    with patch("emails.notifications.schedule_delivery") as sched:
        schedule_notification_emails([_N(), _N(notification_id="n-2")])
        assert sched.call_count == 2