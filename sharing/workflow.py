"""Data sharing workflow — request, approve, grant, revoke, audit."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER
from auth.models import User
from auth.pilot_scope import extract_pilot_case
from catalog.dcat import AccessLevel, get_dataset
from db.gdpr import pseudonymize_name, pseudonymize_sub
from db.models.data_share import DataShareAuditEvent, DataShareGrant, DataShareRequest
from sharing.models import ShareRequestStatus
from sharing.odrl import build_odrl_offer, summarize_policy

DecisionAction = Literal["approve", "reject"]

TERMINAL_REQUEST_STATUSES = frozenset(
    {ShareRequestStatus.APPROVED, ShareRequestStatus.REJECTED, ShareRequestStatus.REVOKED}
)
PROVIDER_ROLES = frozenset({ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE})
REQUESTER_ROLES = frozenset({ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER})


class ShareWorkflowError(ValueError):
    """Invalid data sharing workflow transition or input."""


def user_may_obtain_transfer_credentials(user: User, grant: DataShareGrant) -> bool:
    """Whether the user may request an EDC transfer JWT for this grant."""
    if user.has_role(ROLE_ADMIN):
        return True
    if grant.granted_to_sub == user.sub:
        return True
    user_pilot = extract_pilot_case(user)
    if user_pilot and user_pilot == grant.consumer_pilot.strip().lower():
        if any(user.has_role(role) for role in grant.granted_to_roles):
            return True
    return False


async def get_active_grant(
    session: AsyncSession,
    grant_id: str,
) -> DataShareGrant | None:
    result = await session.execute(
        select(DataShareGrant).where(DataShareGrant.grant_id == grant_id)
    )
    grant = result.scalar_one_or_none()
    if grant is None:
        return None
    now = datetime.now(UTC)
    if grant.revoked_at is not None or grant.expires_at <= now:
        return None
    return grant


def _display_name(user: User | None) -> str:
    if user is None:
        return "system"
    raw = user.name or user.username or user.sub
    return pseudonymize_name(raw)


async def _append_audit(
    session: AsyncSession,
    event_type: str,
    *,
    request_id: str | None = None,
    grant_id: str | None = None,
    actor: User | None = None,
    payload: dict[str, Any] | None = None,
) -> DataShareAuditEvent:
    event = DataShareAuditEvent(
        event_id=str(uuid.uuid4()),
        request_id=request_id,
        grant_id=grant_id,
        event_type=event_type,
        actor_sub=pseudonymize_sub(actor.sub) if actor else None,
        actor_sub_hash=pseudonymize_sub(actor.sub) if actor else None,
        actor_name=_display_name(actor) if actor else "system",
        payload=payload or {},
    )
    session.add(event)
    return event


def _user_pilot(user: User) -> str | None:
    return extract_pilot_case(user)


async def create_share_request(
    session: AsyncSession,
    user: User,
    *,
    dataset_id: str,
    consumer_pilot: str,
    purpose: str = "cross-border-research",
) -> DataShareRequest:
    if not user.has_any_role(*REQUESTER_ROLES):
        raise ShareWorkflowError("Role not permitted to request data sharing")

    dataset = get_dataset(dataset_id)
    if dataset is None:
        raise ShareWorkflowError(f"Unknown dataset: {dataset_id}")
    if dataset.access_level != AccessLevel.RESTRICTED:
        raise ShareWorkflowError("Only restricted datasets require share requests")
    if not dataset.owner_pilot:
        raise ShareWorkflowError("Dataset has no owner pilot")

    provider_pilot = dataset.owner_pilot.strip().lower()
    normalized_consumer = consumer_pilot.strip().lower()
    if normalized_consumer == provider_pilot:
        raise ShareWorkflowError("Consumer pilot must differ from provider pilot")

    user_pilot = _user_pilot(user)
    if not user.has_role(ROLE_ADMIN):
        if not user_pilot or user_pilot != normalized_consumer:
            raise ShareWorkflowError(
                "Users can only request cross-pilot access for their own pilot",
            )

    policy_id = dataset.policy_id or "cross-pilot-municipal"
    odrl_offer = build_odrl_offer(
        policy_id=policy_id,
        dataset_id=dataset.id,
        provider_pilot=provider_pilot,
        consumer_pilot=normalized_consumer,
        purpose=purpose,
    )

    request = DataShareRequest(
        request_id=str(uuid.uuid4()),
        dataset_id=dataset.id,
        provider_pilot=provider_pilot,
        consumer_pilot=normalized_consumer,
        requested_by=user.sub,
        requested_by_name=_display_name(user),
        purpose=purpose,
        status=ShareRequestStatus.PENDING,
        policy_id=policy_id,
        odrl_offer=odrl_offer,
    )
    session.add(request)
    await session.flush()
    await _append_audit(
        session,
        "request_created",
        request_id=request.request_id,
        actor=user,
        payload={
            "dataset_id": dataset.id,
            "provider_pilot": provider_pilot,
            "consumer_pilot": normalized_consumer,
            "purpose": purpose,
        },
    )
    await session.commit()
    await session.refresh(request)
    return request


async def decide_share_request(
    session: AsyncSession,
    user: User,
    *,
    request_id: str,
    action: DecisionAction,
    rationale: str | None = None,
) -> DataShareRequest:
    if not user.has_any_role(*PROVIDER_ROLES):
        raise ShareWorkflowError("Role not permitted to decide share requests")

    result = await session.execute(
        select(DataShareRequest).where(DataShareRequest.request_id == request_id)
    )
    request = result.scalar_one_or_none()
    if request is None:
        raise ShareWorkflowError(f"Share request not found: {request_id}")
    if request.status != ShareRequestStatus.PENDING:
        raise ShareWorkflowError(f"Request is not pending: {request.status}")

    user_pilot = _user_pilot(user)
    if user.has_role(ROLE_MUNICIPAL_EMPLOYEE) and not user.has_role(ROLE_ADMIN):
        if user_pilot != request.provider_pilot:
            raise ShareWorkflowError("Only the provider pilot can decide this request")

    now = datetime.now(UTC)
    request.decided_by = user.sub
    request.decided_by_name = _display_name(user)
    request.decided_at = now
    request.decision_rationale = rationale

    if action == "reject":
        request.status = ShareRequestStatus.REJECTED
        await _append_audit(
            session,
            "request_rejected",
            request_id=request.request_id,
            actor=user,
            payload={"rationale": rationale},
        )
        await session.commit()
        await session.refresh(request)
        return request

    summary = summarize_policy(request.policy_id)
    expires_at = now + timedelta(days=summary.duration_days)
    granted_roles = [ROLE_RESEARCHER]
    if ROLE_MUNICIPAL_EMPLOYEE in REQUESTER_ROLES:
        granted_roles.append(ROLE_MUNICIPAL_EMPLOYEE)

    grant = DataShareGrant(
        grant_id=str(uuid.uuid4()),
        request_id=request.request_id,
        dataset_id=request.dataset_id,
        provider_pilot=request.provider_pilot,
        consumer_pilot=request.consumer_pilot,
        granted_to_roles=granted_roles,
        granted_to_sub=request.requested_by,
        expires_at=expires_at,
    )
    request.status = ShareRequestStatus.APPROVED
    session.add(grant)
    await session.flush()
    await _append_audit(
        session,
        "request_approved",
        request_id=request.request_id,
        grant_id=grant.grant_id,
        actor=user,
        payload={"expires_at": expires_at.isoformat(), "rationale": rationale},
    )
    try:
        from sharing.edc.bridge import EdcBridgeError, sync_grant_to_edc

        await sync_grant_to_edc(session, grant, request)
    except EdcBridgeError as exc:
        raise ShareWorkflowError(str(exc)) from exc
    await session.commit()
    await session.refresh(request)
    return request


async def revoke_grant(
    session: AsyncSession,
    user: User,
    *,
    grant_id: str,
    rationale: str | None = None,
) -> DataShareGrant:
    if not user.has_any_role(ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE):
        raise ShareWorkflowError("Role not permitted to revoke grants")

    result = await session.execute(
        select(DataShareGrant).where(DataShareGrant.grant_id == grant_id)
    )
    grant = result.scalar_one_or_none()
    if grant is None:
        raise ShareWorkflowError(f"Grant not found: {grant_id}")
    if grant.revoked_at is not None:
        raise ShareWorkflowError("Grant is already revoked")

    user_pilot = _user_pilot(user)
    if user.has_role(ROLE_MUNICIPAL_EMPLOYEE) and not user.has_role(ROLE_ADMIN):
        if user_pilot != grant.provider_pilot:
            raise ShareWorkflowError("Only the provider pilot can revoke this grant")

    now = datetime.now(UTC)
    grant.revoked_at = now

    req_result = await session.execute(
        select(DataShareRequest).where(DataShareRequest.request_id == grant.request_id)
    )
    request = req_result.scalar_one_or_none()
    if request is not None:
        request.status = ShareRequestStatus.REVOKED

    await _append_audit(
        session,
        "grant_revoked",
        request_id=grant.request_id,
        grant_id=grant.grant_id,
        actor=user,
        payload={"rationale": rationale},
    )
    try:
        from sharing.edc.bridge import EdcBridgeError, sync_revoke_to_edc

        await sync_revoke_to_edc(session, grant)
    except EdcBridgeError as exc:
        raise ShareWorkflowError(str(exc)) from exc
    await session.commit()
    await session.refresh(grant)
    return grant


async def list_share_requests(
    session: AsyncSession,
    user: User,
    *,
    status: str | None = None,
    limit: int = 50,
) -> list[DataShareRequest]:
    query = select(DataShareRequest).order_by(DataShareRequest.created_at.desc()).limit(limit)
    if status:
        query = query.where(DataShareRequest.status == status)

    if user.has_role(ROLE_ADMIN):
        result = await session.execute(query)
        return list(result.scalars().all())

    user_pilot = _user_pilot(user)
    clauses = []
    if user_pilot:
        clauses.append(DataShareRequest.provider_pilot == user_pilot)
        clauses.append(DataShareRequest.consumer_pilot == user_pilot)
    clauses.append(DataShareRequest.requested_by == user.sub)
    query = query.where(or_(*clauses))
    result = await session.execute(query)
    return list(result.scalars().all())


async def get_share_request(
    session: AsyncSession,
    request_id: str,
) -> DataShareRequest | None:
    result = await session.execute(
        select(DataShareRequest).where(DataShareRequest.request_id == request_id)
    )
    return result.scalar_one_or_none()


async def list_active_grants(
    session: AsyncSession,
    user: User,
    *,
    dataset_id: str | None = None,
) -> list[DataShareGrant]:
    now = datetime.now(UTC)
    query = (
        select(DataShareGrant)
        .where(DataShareGrant.revoked_at.is_(None))
        .where(DataShareGrant.expires_at > now)
        .order_by(DataShareGrant.expires_at.desc())
    )
    if dataset_id:
        query = query.where(DataShareGrant.dataset_id == dataset_id)

    if not user.has_role(ROLE_ADMIN):
        user_pilot = _user_pilot(user)
        clauses = [DataShareGrant.granted_to_sub == user.sub]
        if user_pilot:
            clauses.append(DataShareGrant.consumer_pilot == user_pilot)
            clauses.append(DataShareGrant.provider_pilot == user_pilot)
        query = query.where(or_(*clauses))

    result = await session.execute(query)
    return list(result.scalars().all())


async def list_audit_events(
    session: AsyncSession,
    *,
    request_id: str | None = None,
    limit: int = 100,
) -> list[DataShareAuditEvent]:
    query = (
        select(DataShareAuditEvent)
        .order_by(DataShareAuditEvent.created_at.desc())
        .limit(limit)
    )
    if request_id:
        query = query.where(DataShareAuditEvent.request_id == request_id)
    result = await session.execute(query)
    return list(result.scalars().all())


async def count_active_grants(session: AsyncSession) -> int:
    now = datetime.now(UTC)
    result = await session.execute(
        select(func.count(DataShareGrant.grant_id))
        .where(DataShareGrant.revoked_at.is_(None))
        .where(DataShareGrant.expires_at > now)
    )
    return int(result.scalar_one() or 0)
