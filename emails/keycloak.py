"""Keycloak Admin API recipient resolver for GeoTwin."""

from __future__ import annotations

import logging
from typing import Any

from auth.keycloak_admin import (
    configured_realms,
    fetch_admin_token,
    get_user_by_id,
    list_realm_role_users,
)
from vendor.messaging.types import ResolvedRecipient

logger = logging.getLogger(__name__)

INVALID_EMAIL_SUFFIX = "@example.invalid"
AUDIENCE_KIND = "geotwin_keycloak"


def _display_name(user: dict[str, Any]) -> str | None:
    first = (user.get("firstName") or "").strip()
    last = (user.get("lastName") or "").strip()
    combined = f"{first} {last}".strip()
    if combined:
        return combined
    username = user.get("username")
    if isinstance(username, str) and username.strip():
        return username.strip()
    return None


def _valid_email(user: dict[str, Any]) -> str | None:
    if user.get("enabled") is False:
        return None
    raw = user.get("email")
    if not isinstance(raw, str):
        return None
    address = raw.strip()
    if not address or address.endswith(INVALID_EMAIL_SUFFIX):
        return None
    return address


def _realm_candidates(realm_hint: str | None) -> list[str]:
    realms = configured_realms()
    if realm_hint and realm_hint in realms:
        return [realm_hint]
    return list(realms)


def build_keycloak_audience(
    *,
    recipient_sub: str | None,
    recipient_role: str | None,
    realm_hint: str | None,
) -> dict[str, Any]:
    return {
        "kind": AUDIENCE_KIND,
        "recipient_sub": recipient_sub,
        "recipient_role": recipient_role,
        "realm_hint": realm_hint,
    }


class KeycloakRecipientResolver:
    def resolve(self, audience: dict[str, Any]) -> list[ResolvedRecipient]:
        if audience.get("kind") != AUDIENCE_KIND:
            logger.warning(
                "Unknown audience kind for Keycloak resolver: %s",
                audience.get("kind"),
            )
            return []

        recipient_sub = audience.get("recipient_sub")
        recipient_role = audience.get("recipient_role")
        realm_hint = audience.get("realm_hint")

        try:
            token = fetch_admin_token()
        except Exception as exc:
            logger.warning("Email recipient resolution skipped (Keycloak): %s", exc)
            return []

        if recipient_sub:
            for realm in _realm_candidates(
                realm_hint if isinstance(realm_hint, str) else None,
            ):
                try:
                    user = get_user_by_id(token, realm, str(recipient_sub))
                except RuntimeError as exc:
                    logger.debug("User lookup failed in %s: %s", realm, exc)
                    continue
                if not user:
                    continue
                address = _valid_email(user)
                if address:
                    return [
                        ResolvedRecipient(email=address, display_name=_display_name(user)),
                    ]
            return []

        if not recipient_role:
            return []

        role = str(recipient_role)
        seen: set[str] = set()
        recipients: list[ResolvedRecipient] = []
        for realm in _realm_candidates(
            realm_hint if isinstance(realm_hint, str) else None,
        ):
            offset = 0
            page_size = 100
            while True:
                try:
                    users = list_realm_role_users(
                        token,
                        realm,
                        role,
                        first=offset,
                        max_results=page_size,
                    )
                except RuntimeError as exc:
                    logger.warning(
                        "Role user list failed realm=%s role=%s: %s",
                        realm,
                        role,
                        exc,
                    )
                    break
                if not users:
                    break
                for user in users:
                    address = _valid_email(user)
                    if not address or address in seen:
                        continue
                    seen.add(address)
                    recipients.append(
                        ResolvedRecipient(email=address, display_name=_display_name(user)),
                    )
                if len(users) < page_size:
                    break
                offset += page_size
        return recipients