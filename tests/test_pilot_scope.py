"""Tests for dashboard pilot scope resolution."""

from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER
from auth.models import User
from auth.pilot_scope import (
    DashboardProfile,
    allowed_pilot_cases,
    dashboard_profile,
    extract_pilot_case,
    show_platform_operations,
)


def _user(*roles: str, pilot_case: str | None = None) -> User:
    claims: dict[str, object] = {}
    if pilot_case:
        claims["pilotCase"] = pilot_case
    return User(
        sub="test-user",
        username="demo",
        roles=frozenset(roles),
        claims=claims,
    )


def test_municipal_employee_scoped_to_pilot_case() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="sandanski")
    assert dashboard_profile(user) == DashboardProfile.MUNICIPAL
    assert allowed_pilot_cases(user) == ("sandanski",)
    assert extract_pilot_case(user) == "sandanski"
    assert show_platform_operations(user) is False


def test_researcher_sees_all_pilots() -> None:
    user = _user(ROLE_RESEARCHER)
    assert dashboard_profile(user) == DashboardProfile.RESEARCH
    assert set(allowed_pilot_cases(user)) == {"nestos", "sandanski"}


def test_admin_sees_platform_operations() -> None:
    user = _user(ROLE_ADMIN)
    assert dashboard_profile(user) == DashboardProfile.ADMIN
    assert show_platform_operations(user) is True
    assert set(allowed_pilot_cases(user)) == {"nestos", "sandanski"}
