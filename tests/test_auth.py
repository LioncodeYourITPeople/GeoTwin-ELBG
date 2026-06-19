import pytest

from auth.authorization import require_roles
from auth.exceptions import AuthorizationError
from auth.models import User, extract_roles, extract_roles_from_token, user_from_token


def test_extract_roles_merges_realm_and_client_roles():
    payload = {
        "sub": "user-1",
        "realm_access": {"roles": ["viewer", "offline_access"]},
        "resource_access": {
            "geotwin-api": {"roles": ["editor", "viewer"]},
        },
    }

    roles = extract_roles(payload, "geotwin-api")

    assert roles == frozenset({"viewer", "offline_access", "editor"})


def test_user_role_helpers():
    user = User(sub="1", roles=frozenset({"admin", "viewer"}))

    assert user.has_role("admin")
    assert user.has_any_role("editor", "viewer")
    assert user.has_all_roles("admin", "viewer")
    assert not user.has_role("editor")


def test_user_from_token():
    user = user_from_token(
        {
            "sub": "abc",
            "preferred_username": "alice",
            "email": "alice@example.com",
            "name": "Alice",
            "realm_access": {"roles": ["viewer"]},
            "resource_access": {},
        },
        client_id="geotwin-api",
    )

    assert user.username == "alice"
    assert user.email == "alice@example.com"
    assert user.has_role("viewer")


def test_extract_roles_from_token_merges_azp_client():
    payload = {
        "sub": "user-1",
        "azp": "geotwin-dashboard",
        "realm_access": {"roles": ["viewer"]},
        "resource_access": {
            "geotwin-dashboard": {"roles": ["dashboard-user"]},
        },
    }

    roles = extract_roles_from_token(payload, primary_client_id="geotwin-api")

    assert roles == frozenset({"viewer", "dashboard-user"})


def test_verifier_accepts_dashboard_client_azp():
    from auth.config import AuthSettings
    from auth.verifier import KeycloakVerifier

    verifier = KeycloakVerifier(AuthSettings())
    verifier._validate_authorized_party({"azp": "geotwin-dashboard"})


def test_require_roles_any():
    user = User(sub="1", roles=frozenset({"viewer"}))
    check = require_roles("admin", "viewer")

    assert check(user) is user


def test_require_roles_all():
    user = User(sub="1", roles=frozenset({"viewer"}))
    check = require_roles("admin", "viewer", require_all=True)

    with pytest.raises(AuthorizationError):
        check(user)
