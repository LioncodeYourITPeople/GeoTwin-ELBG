from auth.keycloak_roles import (
    GEOTWIN_GROUPS,
    GEOTWIN_REALM_ROLES,
    ROLE_ADMIN,
    ROLE_MUNICIPAL_EMPLOYEE,
    ROLE_RESEARCHER,
)


def test_geotwin_realm_roles_include_greek_role_labels() -> None:
    descriptions = {role["name"]: role["description"] for role in GEOTWIN_REALM_ROLES}
    assert ROLE_ADMIN in descriptions
    assert "Δημοτικός υπάλληλος" in descriptions[ROLE_MUNICIPAL_EMPLOYEE]
    assert "Ερευνητής" in descriptions[ROLE_RESEARCHER]


def test_geotwin_groups_map_to_realm_roles() -> None:
    group_roles = {group["name"]: group["roles"] for group in GEOTWIN_GROUPS}
    assert group_roles["admin"] == [ROLE_ADMIN]
    assert group_roles["municipal-employees"] == [ROLE_MUNICIPAL_EMPLOYEE]
    assert group_roles["researchers"] == [ROLE_RESEARCHER]
