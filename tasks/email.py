"""Procrastinate tasks for email delivery."""

from __future__ import annotations

import logging
from typing import Any

import procrastinate

from vendor.messaging.delivery import deliver_from_dict

logger = logging.getLogger(__name__)

email_bp = procrastinate.Blueprint()


@email_bp.task(retry=True, name="send_email_delivery")
def send_email_delivery(payload: dict[str, Any]) -> dict[str, Any]:
    """Resolve audience and send email (host wiring must be applied first)."""
    from emails.wiring import apply_messaging_wiring

    apply_messaging_wiring()
    return deliver_from_dict(payload)


# Backward-compatible task name for in-flight jobs
@email_bp.task(retry=True, name="send_notification_email")
def send_notification_email(payload: dict[str, Any]) -> dict[str, Any]:
    return send_email_delivery(payload)