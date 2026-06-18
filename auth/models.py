from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class User:
    """Authenticated Keycloak user derived from an access token."""

    sub: str
    username: str | None = None
    email: str | None = None
    name: str | None = None
    roles: frozenset[str] = field(default_factory=frozenset)
    claims: dict[str, Any] = field(default_factory=dict)

    def has_role(self, role: str) -> bool:
        return role in self.roles

    def has_any_role(self, *roles: str) -> bool:
        return any(role in self.roles for role in roles)

    def has_all_roles(self, *roles: str) -> bool:
        return all(role in self.roles for role in roles)


def extract_roles(payload: dict[str, Any], client_id: str) -> frozenset[str]:
    """Merge realm roles and client roles from a Keycloak access token."""
    roles: set[str] = set()

    realm_access = payload.get("realm_access") or {}
    roles.update(realm_access.get("roles") or [])

    resource_access = payload.get("resource_access") or {}
    client_access = resource_access.get(client_id) or {}
    roles.update(client_access.get("roles") or [])

    return frozenset(roles)


def user_from_token(payload: dict[str, Any], *, client_id: str) -> User:
    return User(
        sub=str(payload["sub"]),
        username=payload.get("preferred_username"),
        email=payload.get("email"),
        name=payload.get("name"),
        roles=extract_roles(payload, client_id),
        claims=payload,
    )
