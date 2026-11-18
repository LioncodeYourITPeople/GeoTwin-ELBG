"""Portable deliver() integration."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from vendor.messaging.delivery import deliver
from vendor.messaging.registry import configure_recipient_resolver, reset_registry
from vendor.messaging.service import reset_email_service_cache
from vendor.messaging.types import EmailDeliveryRequest, ResolvedRecipient, SendResult


class _StaticResolver:
    def resolve(self, audience: dict) -> list[ResolvedRecipient]:
        return [ResolvedRecipient(email="user@example.com", display_name="User")]


@pytest.fixture(autouse=True)
def _clear() -> None:
    reset_registry()
    reset_email_service_cache()
    yield
    reset_registry()
    reset_email_service_cache()


def test_deliver_sends_to_resolved_recipients() -> None:
    configure_recipient_resolver(_StaticResolver())
    request = EmailDeliveryRequest(
        delivery_id="x1",
        category="alert",
        subject="Subject",
        body="Hello",
        audience={"kind": "test"},
    )
    with patch("vendor.messaging.delivery.send_email") as send:
        send.return_value = SendResult(ok=True, provider="noop")
        result = deliver(request)
    assert result.sent == 1
    send.assert_called_once()