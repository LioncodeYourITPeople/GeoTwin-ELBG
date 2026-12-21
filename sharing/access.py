"""Central access decisions for sovereign data sharing."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.data_share import DataShareGrant

from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE
from auth.models import User
from auth.pilot_scope import extract_pilot_case
from broker.ngsi_attrs import infer_pilot_case, ngsi_property_value
from catalog.dcat import (
    AccessLevel,
    dataset_for_storage_prefix,
    get_dataset,
    list_datasets,
)
from sharing.models import AccessDecision
from sharing.workflow import list_active_grants


def _entity_pilot_case(entity: dict) -> str | None:
    pilot = entity.get("pilotCase")
    if isinstance(pilot, dict):
        value = pilot.get("value")
        if isinstance(value, str):
            return value.strip().lower()
    return None


async def _has_active_grant(
    session: AsyncSession,
    user: User,
    *,
    dataset_id: str,
    consumer_pilot: str | None = None,
) -> str | None:
    grants = await list_active_grants(session, user, dataset_id=dataset_id)
    user_pilot = extract_pilot_case(user)
    for grant in grants:
        if grant.granted_to_sub == user.sub:
            return grant.grant_id
        if user_pilot and grant.consumer_pilot == user_pilot:
            if any(user.has_role(role) for role in grant.granted_to_roles):
                return grant.grant_id
    return None


async def can_access_dataset(
    session: AsyncSession,
    user: User | None,
    dataset_id: str,
    *,
    action: str = "read",
) -> AccessDecision:
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return AccessDecision(allowed=False, reason="dataset_not_found", dataset_id=dataset_id)

    if dataset.access_level == AccessLevel.OPEN:
        return AccessDecision(allowed=True, reason="open_dataset", dataset_id=dataset_id)

    if user is None:
        return AccessDecision(allowed=False, reason="authentication_required", dataset_id=dataset_id)

    if action != "read":
        if not user.has_role(ROLE_ADMIN):
            return AccessDecision(allowed=False, reason="write_not_permitted", dataset_id=dataset_id)

    if dataset.access_level == AccessLevel.CONFIDENTIAL:
        if user.has_role(ROLE_ADMIN):
            return AccessDecision(allowed=True, reason="admin_confidential", dataset_id=dataset_id)
        owner = dataset.owner_pilot
        user_pilot = extract_pilot_case(user)
        if (
            owner
            and user_pilot == owner
            and user.has_role(ROLE_MUNICIPAL_EMPLOYEE)
        ):
            return AccessDecision(allowed=True, reason="owner_confidential", dataset_id=dataset_id)
        return AccessDecision(allowed=False, reason="confidential_denied", dataset_id=dataset_id)

    if user.has_role(ROLE_ADMIN):
        return AccessDecision(allowed=True, reason="admin", dataset_id=dataset_id)

    owner = dataset.owner_pilot
    user_pilot = extract_pilot_case(user)
    if owner and user_pilot == owner and user.has_role(ROLE_MUNICIPAL_EMPLOYEE):
        return AccessDecision(allowed=True, reason="owner_pilot", dataset_id=dataset_id)

    grant_id = await _has_active_grant(session, user, dataset_id=dataset.id, consumer_pilot=user_pilot)
    if grant_id:
        return AccessDecision(
            allowed=True,
            reason="active_grant",
            dataset_id=dataset_id,
            grant_id=grant_id,
        )

    return AccessDecision(allowed=False, reason="grant_required", dataset_id=dataset_id)


async def can_access_dataset_via_transfer_token(
    session: AsyncSession,
    token: str,
    dataset_id: str,
) -> AccessDecision:
    from sharing.edc.transfer_token import TransferTokenError, decode_transfer_token

    try:
        claims = decode_transfer_token(token)
    except TransferTokenError:
        return AccessDecision(
            allowed=False,
            reason="invalid_transfer_token",
            dataset_id=dataset_id,
        )

    if claims.dataset_id != dataset_id:
        return AccessDecision(
            allowed=False,
            reason="transfer_token_dataset_mismatch",
            dataset_id=dataset_id,
        )

    result = await session.execute(
        select(DataShareGrant).where(DataShareGrant.grant_id == claims.grant_id)
    )
    grant = result.scalar_one_or_none()
    if grant is None:
        return AccessDecision(allowed=False, reason="grant_not_found", dataset_id=dataset_id)

    now = datetime.now(UTC)
    if grant.revoked_at is not None:
        return AccessDecision(allowed=False, reason="grant_revoked", dataset_id=dataset_id)
    if grant.expires_at < now:
        return AccessDecision(allowed=False, reason="grant_expired", dataset_id=dataset_id)
    if grant.dataset_id != dataset_id:
        return AccessDecision(allowed=False, reason="grant_dataset_mismatch", dataset_id=dataset_id)
    if grant.consumer_pilot.strip().lower() != claims.consumer_pilot:
        return AccessDecision(
            allowed=False,
            reason="transfer_token_pilot_mismatch",
            dataset_id=dataset_id,
        )

    return AccessDecision(
        allowed=True,
        reason="edc_transfer_grant",
        dataset_id=dataset_id,
        grant_id=grant.grant_id,
    )


async def resolve_dataset_access(
    session: AsyncSession,
    dataset_id: str,
    *,
    user: User | None,
    authorization: str | None = None,
    action: str = "read",
) -> AccessDecision:
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        if token and token.count(".") == 2:
            transfer_decision = await can_access_dataset_via_transfer_token(
                session,
                token,
                dataset_id,
            )
            if transfer_decision.allowed or transfer_decision.reason != "invalid_transfer_token":
                return transfer_decision
    return await can_access_dataset(session, user, dataset_id, action=action)


async def can_access_storage_key(
    session: AsyncSession,
    user: User | None,
    storage_key: str,
) -> AccessDecision:
    dataset = dataset_for_storage_prefix(storage_key)
    if dataset is None:
        if user is None:
            return AccessDecision(allowed=False, reason="authentication_required")
        return AccessDecision(allowed=True, reason="unclassified_storage")
    return await can_access_dataset(session, user, dataset.id)


async def can_access_entity(
    session: AsyncSession,
    user: User | None,
    entity: dict,
) -> AccessDecision:
    entity_type = entity.get("type")
    if not isinstance(entity_type, str):
        return AccessDecision(allowed=False, reason="invalid_entity")

    pilot_case = _entity_pilot_case(entity)
    matching = [
        ds
        for ds in list_datasets()
        if ds.ngsi_entity_type == entity_type
        and ds.access_level != AccessLevel.OPEN
        and (not pilot_case or not ds.owner_pilot or ds.owner_pilot == pilot_case)
    ]
    if not matching:
        return AccessDecision(allowed=True, reason="open_entity_type")

    for dataset in matching:
        decision = await can_access_dataset(session, user, dataset.id)
        if not decision.allowed:
            return decision
    return AccessDecision(allowed=True, reason="entity_allowed")


def is_open_entity_type(entity_type: str | None) -> bool:
    if not entity_type:
        return False
    for dataset in list_datasets():
        if dataset.ngsi_entity_type == entity_type and dataset.access_level == AccessLevel.OPEN:
            return True
    return False


def is_public_broker_entity(entity: dict) -> bool:
    """Whether an NGSI-LD entity may be exposed without authentication."""
    entity_type = entity.get("type")
    if not isinstance(entity_type, str):
        return False
    if not is_open_entity_type(entity_type):
        return False
    pilot_case = _entity_pilot_case(entity)
    data_source = _payload_data_source(entity, entity_type)
    if data_source == "municipal":
        return False
    if pilot_case:
        for dataset in list_datasets():
            if (
                dataset.access_level != AccessLevel.OPEN
                and dataset.owner_pilot == pilot_case
                and dataset.ngsi_entity_type == entity_type
            ):
                return False
    return True


async def expanded_pilot_cases(
    session: AsyncSession,
    user: User,
    base_pilots: tuple[str, ...],
) -> tuple[str, ...]:
    """Extend pilot scope with cross-pilot grants for restricted observation queries."""
    if user.has_role(ROLE_ADMIN):
        return base_pilots

    expanded = set(base_pilots)
    grants = await list_active_grants(session, user)
    user_pilot = extract_pilot_case(user)
    for grant in grants:
        if user_pilot and grant.consumer_pilot == user_pilot:
            expanded.add(grant.provider_pilot)
    return tuple(sorted(expanded))


def _payload_data_source(entity: dict, entity_type: str | None = None) -> str | None:
    value = ngsi_property_value(entity, "dataSource", entity_type=entity_type)
    return str(value).strip().lower() if value is not None else None


def is_public_observation_entity(entity: dict, entity_type: str) -> bool:
    """Whether a historized observation may appear on /api/open/ngsi-ld/history."""
    if not is_open_entity_type(entity_type):
        return False
    data_source = _payload_data_source(entity, entity_type)
    if data_source == "municipal":
        return False
    pilot_case = infer_pilot_case(entity)
    if pilot_case:
        for dataset in list_datasets():
            if (
                dataset.access_level != AccessLevel.OPEN
                and dataset.owner_pilot == pilot_case
                and dataset.ngsi_entity_type == entity_type
                and data_source in {None, "", "municipal"}
            ):
                return False
    return True
