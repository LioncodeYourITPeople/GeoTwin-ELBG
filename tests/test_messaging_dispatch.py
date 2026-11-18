"""Email schedule / defer hook tests."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from vendor.messaging.config import get_messaging_settings
from vendor.messaging.delivery import schedule_delivery
from vendor.messaging.registry import configure_defer_hook, reset_registry
from vendor.messaging.service import reset_email_service_cache
from vendor.messaging.types import EmailDeliveryRequest


@pytest.fixture(autouse=True)
def _clear_messaging() -> None:
    reset_email_service_cache()
    reset_registry()
    yield
    reset_email_service_cache()
    reset_registry()


def test_schedule_skips_when_email_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    reset_email_service_cache()
    mock = MagicMock()
    configure_defer_hook(mock)
    schedule_delivery(
        EmailDeliveryRequest(
            delivery_id="d1",
            category="test",
            subject="S",
            body="B",
            audience={"kind": "noop"},
        ),
    )
    mock.assert_not_called()


def test_schedule_calls_defer_hook(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMAIL_ENABLED", "true")
    reset_email_service_cache()
    assert get_messaging_settings().email_enabled is True

    mock = MagicMock()
    configure_defer_hook(mock)
    schedule_delivery(
        EmailDeliveryRequest(
            delivery_id="d1",
            category="proposal_created",
            subject="Title",
            body="Body",
            audience={"kind": "geotwin_keycloak", "recipient_role": "admin"},
            context={"action_path": "proposals/p1"},
        ),
    )
    mock.assert_called_once()
    payload = mock.call_args.kwargs["payload"]
    assert payload["delivery_id"] == "d1"
    assert payload["category"] == "proposal_created"