"""Resolve dashboard scope from Keycloak roles, realm issuer, and pilot attributes."""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum

from auth.keycloak_roles import (
    ROLE_ADMIN,
    ROLE_MUNICIPAL_EMPLOYEE,
    ROLE_RESEARCHER,
)
from auth.models import User
from sources.pilot_regions import PILOT_REGIONS

DEFAULT_MUNICIPAL_PILOT = "nestos"


class DashboardProfile(StrEnum):
    ADMIN = "admin"
    MUNICIPAL = "municipal"
    RESEARCH = "research"


def _all_pilot_cases() -> tuple[str, ...]:
    return tuple(region.region_id for region in PILOT_REGIONS)


def _claim_pilot_case(user: User) -> str | None:
    for key in ("pilotCase", "pilot_case"):
        value = user.claims.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip().lower()
        if isinstance(value, list) and value:
            first = value[0]
            if isinstance(first, str) and first.strip():
                return first.strip().lower()
    return None


def _realm_from_issuer(user: User) -> str | None:
    iss = user.claims.get("iss")
    if not isinstance(iss, str) or not iss:
        return None
    marker = "/realms/"
    idx = iss.rfind(marker)
    if idx < 0:
        return None
    realm = iss[idx + len(marker) :].strip("/").lower()
    return realm or None


def _username_pilot_hint(user: User) -> str | None:
    username = (user.username or user.email or "").lower()
    for region in PILOT_REGIONS:
        if region.region_id in username or region.municipality.lower() in username:
            return region.region_id
    return None


def extract_home_realm(user: User) -> str | None:
    """Keycloak realm that issued the access token, when it matches a pilot id."""
    realm = _realm_from_issuer(user)
    if realm and realm in _all_pilot_cases():
        return realm
    return None


def extract_pilot_case(user: User) -> str | None:
    """Primary / home pilot municipality for the authenticated user."""
    return (
        extract_home_realm(user)
        or _claim_pilot_case(user)
        or _username_pilot_hint(user)
    )


def dashboard_profile(user: User) -> DashboardProfile:
    if user.has_role(ROLE_ADMIN):
        return DashboardProfile.ADMIN
    if user.has_role(ROLE_MUNICIPAL_EMPLOYEE):
        return DashboardProfile.MUNICIPAL
    if user.has_role(ROLE_RESEARCHER):
        return DashboardProfile.RESEARCH
    return DashboardProfile.RESEARCH


def operator_home_pilot(user: User) -> str:
    """Home municipality for operator CRUD (Keycloak pilotCase / realm), not admin-wide scope."""
    pilot = extract_pilot_case(user) or DEFAULT_MUNICIPAL_PILOT
    all_cases = _all_pilot_cases()
    if pilot not in all_cases:
        return DEFAULT_MUNICIPAL_PILOT
    return pilot.strip().lower()


def allowed_pilot_cases(user: User) -> tuple[str, ...]:
    profile = dashboard_profile(user)
    all_cases = _all_pilot_cases()

    if profile == DashboardProfile.ADMIN:
        return all_cases

    pilot = extract_pilot_case(user) or DEFAULT_MUNICIPAL_PILOT
    if pilot not in all_cases:
        return (DEFAULT_MUNICIPAL_PILOT,)
    return (pilot,)


def municipality_label(pilot_case: str) -> str:
    for region in PILOT_REGIONS:
        if region.region_id == pilot_case:
            return region.municipality
    return pilot_case.title()


def show_platform_operations(user: User) -> bool:
    return dashboard_profile(user) == DashboardProfile.ADMIN


def can_export_reports(user: User) -> bool:
    return user.has_any_role(ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER)


def audit_pilot_scope(user: User) -> str:
    """Value recorded on security audit events for this user."""
    if dashboard_profile(user) == DashboardProfile.ADMIN:
        return "all"
    pilot = extract_pilot_case(user)
    return pilot or DEFAULT_MUNICIPAL_PILOT


def intersect_pilot_cases(
    requested: Sequence[str] | None,
    allowed: Sequence[str],
) -> tuple[str, ...]:
    """Return the intersection of ``requested`` pilots with ``allowed``.

    Empty/missing ``requested`` means "use the full allowed set".
    Default client payloads often list every pilot; those are clamped to scope.
    Raises ``ValueError`` only when none of the requested pilots are allowed.
    """
    allowed_tuple = tuple(str(p).strip().lower() for p in allowed if str(p).strip())
    allowed_set = set(allowed_tuple)
    if not requested:
        return allowed_tuple

    normalized = tuple(
        part.strip().lower()
        for part in requested
        if isinstance(part, str) and part.strip()
    )
    if not normalized:
        return allowed_tuple

    scoped = tuple(pilot for pilot in normalized if pilot in allowed_set)
    if not scoped:
        raise ValueError(
            f"Pilot case(s) not in your scope: {', '.join(normalized)}",
        )
    return scoped


def pilot_in_scope(pilot_case: str | None, allowed: Sequence[str]) -> bool:
    if not pilot_case:
        return False
    return pilot_case.strip().lower() in {str(p).strip().lower() for p in allowed}
