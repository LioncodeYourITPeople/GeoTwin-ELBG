"""GeoTwin Keycloak recipient resolver tests."""

from __future__ import annotations

from unittest.mock import patch

from emails.keycloak import KeycloakRecipientResolver, build_keycloak_audience
from vendor.messaging.registry import reset_registry


def setup_function() -> None:
    reset_registry()


def test_resolve_direct_sub() -> None:
    resolver = KeycloakRecipientResolver()
    audience = build_keycloak_audience(
        recipient_sub="user-uuid",
        recipient_role=None,
        realm_hint="nestos",
    )
    with (
        patch("emails.keycloak.fetch_admin_token", return_value="token"),
        patch(
            "emails.keycloak.get_user_by_id",
            return_value={
                "enabled": True,
                "email": "ops@municipality.example",
                "firstName": "Ada",
                "lastName": "Lovelace",
            },
        ),
    ):
        recipients = resolver.resolve(audience)

    assert len(recipients) == 1
    assert recipients[0].email == "ops@municipality.example"


def test_resolve_role_filters_invalid_emails() -> None:
    resolver = KeycloakRecipientResolver()
    audience = build_keycloak_audience(
        recipient_sub=None,
        recipient_role="admin",
        realm_hint="sandanski",
    )
    with (
        patch("emails.keycloak.fetch_admin_token", return_value="token"),
        patch(
            "emails.keycloak.list_realm_role_users",
            return_value=[
                {"enabled": True, "email": "good@example.com", "username": "good"},
                {"enabled": True, "email": "dev@example.invalid", "username": "dev"},
            ],
        ),
    ):
        recipients = resolver.resolve(audience)

    assert len(recipients) == 1
    assert recipients[0].email == "good@example.com"