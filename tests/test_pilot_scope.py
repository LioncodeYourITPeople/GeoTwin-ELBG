"""Tests for dashboard pilot scope resolution."""

from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER
from auth.models import User
from auth.pilot_scope import (
    DashboardProfile,
    allowed_pilot_cases,
    audit_pilot_scope,
    dashboard_profile,
    extract_pilot_case,
    show_platform_operations,
)


def _user(
    *roles: str,
    pilot_case: str | None = None,
    iss: str | None = None,
    username: str = "demo",
) -> User:
    claims: dict[str, object] = {}
    if pilot_case:
        claims["pilotCase"] = pilot_case
    if iss:
        claims["iss"] = iss
    return User(
        sub="test-user",
        username=username,
        roles=frozenset(roles),
        claims=claims,
    )


def test_municipal_employee_scoped_to_pilot_case() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="sandanski")
    assert dashboard_profile(user) == DashboardProfile.MUNICIPAL
    assert allowed_pilot_cases(user) == ("sandanski",)
    assert extract_pilot_case(user) == "sandanski"
    assert show_platform_operations(user) is False


def test_municipal_employee_scoped_from_issuer_realm() -> None:
    user = _user(
        ROLE_MUNICIPAL_EMPLOYEE,
        iss="http://127.0.0.1:8080/realms/sandanski",
    )
    assert allowed_pilot_cases(user) == ("sandanski",)
    assert extract_pilot_case(user) == "sandanski"
    assert audit_pilot_scope(user) == "sandanski"


def test_researcher_sees_home_pilot_only() -> None:
    user = _user(
        ROLE_RESEARCHER,
        iss="http://127.0.0.1:8080/realms/nestos",
        pilot_case="nestos",
    )
    assert dashboard_profile(user) == DashboardProfile.RESEARCH
    assert allowed_pilot_cases(user) == ("nestos",)
    assert audit_pilot_scope(user) == "nestos"


def test_admin_sees_platform_operations() -> None:
    user = _user(
        ROLE_ADMIN,
        iss="http://127.0.0.1:8080/realms/nestos",
    )
    assert dashboard_profile(user) == DashboardProfile.ADMIN
    assert show_platform_operations(user) is True
    assert set(allowed_pilot_cases(user)) == {"nestos", "sandanski"}
    assert audit_pilot_scope(user) == "all"


def test_intersect_clamps_default_both_pilots_to_home() -> None:
    from auth.pilot_scope import intersect_pilot_cases

    assert intersect_pilot_cases(
        ["nestos", "sandanski"],
        ("nestos",),
    ) == ("nestos",)


def test_intersect_rejects_when_none_allowed() -> None:
    from auth.pilot_scope import intersect_pilot_cases
    import pytest

    with pytest.raises(ValueError, match="not in your scope"):
        intersect_pilot_cases(["sandanski"], ("nestos",))
