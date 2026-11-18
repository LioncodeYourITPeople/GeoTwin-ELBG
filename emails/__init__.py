"""GeoTwin adapter for the portable ``vendor.messaging`` package."""

from .notifications import schedule_notification_emails
from .wiring import apply_messaging_wiring

__all__ = ["apply_messaging_wiring", "schedule_notification_emails"]