"""GeoTwin Keycloak realm roles and groups (authorization)."""

from typing import TypedDict


class RealmRoleSpec(TypedDict):
    name: str
    description: str


class GroupSpec(TypedDict):
    name: str
    roles: list[str]


# Slugs in JWT (realm_access.roles). Descriptions keep Greek labels for the admin UI.
GEOTWIN_REALM_ROLES: tuple[RealmRoleSpec, ...] = (
    {
        "name": "admin",
        "description": "Admin — πλήρης διαχείριση πλατφόρμας",
    },
    {
        "name": "municipal-employee",
        "description": "Δημοτικός υπάλληλος — λειτουργίες πιλοτικού δήμου",
    },
    {
        "name": "researcher",
        "description": "Ερευνητής — ανάλυση δεδομένων και επιστημονική επικύρωση",
    },
)

GEOTWIN_GROUPS: tuple[GroupSpec, ...] = (
    {"name": "admin", "roles": ["admin"]},
    {"name": "municipal-employees", "roles": ["municipal-employee"]},
    {"name": "researchers", "roles": ["researcher"]},
)

# Default realm role for the imported demo user (dashboard login).
DEMO_USER_REALM_ROLES: tuple[str, ...] = ("municipal-employee",)

ROLE_ADMIN = "admin"
ROLE_MUNICIPAL_EMPLOYEE = "municipal-employee"
ROLE_RESEARCHER = "researcher"
