"""Resolve dashboard scope from Keycloak roles and pilot attributes."""

from __future__ import annotations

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


def _username_pilot_hint(user: User) -> str | None:
    username = (user.username or user.email or "").lower()
    for region in PILOT_REGIONS:
        if region.region_id in username or region.municipality.lower() in username:
            return region.region_id
    return None


def extract_pilot_case(user: User) -> str | None:
    """Primary pilot municipality for municipal employees."""
    return _claim_pilot_case(user) or _username_pilot_hint(user)


def dashboard_profile(user: User) -> DashboardProfile:
    if user.has_role(ROLE_ADMIN):
        return DashboardProfile.ADMIN
    if user.has_role(ROLE_MUNICIPAL_EMPLOYEE):
        return DashboardProfile.MUNICIPAL
    if user.has_role(ROLE_RESEARCHER):
        return DashboardProfile.RESEARCH
    return DashboardProfile.RESEARCH


def allowed_pilot_cases(user: User) -> tuple[str, ...]:
    profile = dashboard_profile(user)
    all_cases = tuple(region.region_id for region in PILOT_REGIONS)

    if profile == DashboardProfile.ADMIN:
        return all_cases
    if profile == DashboardProfile.RESEARCH:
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
