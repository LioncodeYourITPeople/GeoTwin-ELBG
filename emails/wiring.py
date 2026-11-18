"""Register GeoTwin resolvers and queue hooks for ``messaging``."""

from __future__ import annotations

from typing import Any

from vendor.messaging.composer import PlainTextComposer
from vendor.messaging.registry import configure_composer, configure_defer_hook, configure_recipient_resolver

from .keycloak import KeycloakRecipientResolver

_wired = False


def _defer_email_delivery(*, payload: dict[str, Any]) -> None:
    from tasks.email import send_email_delivery

    send_email_delivery.defer(payload=payload)


def apply_messaging_wiring() -> None:
    global _wired  # noqa: PLW0603
    if _wired:
        return
    configure_recipient_resolver(KeycloakRecipientResolver())
    configure_composer(PlainTextComposer())
    configure_defer_hook(_defer_email_delivery)
    _wired = True