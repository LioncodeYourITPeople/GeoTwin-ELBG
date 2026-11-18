"""SMTP backend tests."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from vendor.messaging.backends.smtp import SmtpBackend
from vendor.messaging.config import MessagingSettings
from vendor.messaging.types import EmailMessage


def test_smtp_backend_sends_with_starttls() -> None:
    settings = MessagingSettings.model_construct(
        email_enabled=True,
        email_provider="smtp",
        smtp_host="sandbox.smtp.mailtrap.io",
        smtp_port=2525,
        smtp_user="user",
        smtp_password="pass",
        smtp_starttls=True,
        smtp_ssl=False,
        smtp_timeout=30.0,
        email_from="GeoTwin <noreply@local>",
        app_public_url="http://localhost:3000",
    )
    backend = SmtpBackend(settings)
    message = EmailMessage(
        to_address="operator@example.com",
        subject="Test",
        body_text="Hello",
        from_address="GeoTwin <noreply@local>",
    )

    mock_smtp = MagicMock()
    mock_smtp.__enter__.return_value = mock_smtp

    with patch("vendor.messaging.backends.smtp.smtplib.SMTP", return_value=mock_smtp):
        result = backend.send(message)

    assert result.ok is True
    mock_smtp.starttls.assert_called_once()
    mock_smtp.login.assert_called_once_with("user", "pass")
    mock_smtp.send_message.assert_called_once()