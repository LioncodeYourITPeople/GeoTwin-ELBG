"""GDPR utilities — anonymization, data export, pseudonymization, retention."""

from __future__ import annotations

import hashlib
import logging
import os
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.proposal import Proposal, ProposalAuditEvent, ProposalComment
from db.models.data_share import DataShareAuditEvent, DataShareGrant, DataShareRequest
from db.models.security_audit import SecurityAuditEvent

logger = logging.getLogger(__name__)

_HASH_SALT = os.environ.get("AUDIT_PEPPER", "geotwin-gdpr-pseudonym-v1")
_DEFAULT_RETENTION_MONTHS = 12


def get_retention_months() -> int:
    raw = os.environ.get("GDPR_RETENTION_MONTHS", str(_DEFAULT_RETENTION_MONTHS))
    try:
        return max(1, int(raw))
    except ValueError:
        return _DEFAULT_RETENTION_MONTHS


def is_pseudonymized_identifier(value: str | None) -> bool:
    if not value:
        return True
    return (
        value.startswith("deleted_user_")
        or value.startswith("pseudonym_")
        or value.startswith("sub_pseudonym_")
    )


def pseudonymize_name(name: str) -> str:
    """Deterministic pseudonym for display names in audit logs."""
    digest = hashlib.sha256(f"{_HASH_SALT}:{name}".encode()).hexdigest()[:12]
    return f"pseudonym_{digest}"


def pseudonymize_email(email: str) -> str:
    """One-way hash for email addresses."""
    return hashlib.sha256(f"{_HASH_SALT}:{email}".encode()).hexdigest()[:16]


def pseudonymize_sub(sub: str) -> str:
    """Deterministic pseudonym for user subject identifiers in audit logs."""
    digest = hashlib.sha256(f"{_HASH_SALT}:{sub}".encode()).hexdigest()[:12]
    return f"sub_pseudonym_{digest}"


def pseudonymize_ip(ip: str) -> str:
    """One-way hash for client IP addresses in access logs."""
    if ip in ("-", "anonymous"):
        return ip
    digest = hashlib.sha256(f"{_HASH_SALT}:{ip}".encode()).hexdigest()[:12]
    return f"ip_{digest}"


async def export_user_data(
    session: AsyncSession,
    user_sub: str,
) -> dict[str, Any]:
    """Aggregate all personal data linked to a user (GDPR Art. 20 portability)."""
    sub_hash = pseudonymize_sub(user_sub)
    sub_match = (user_sub, sub_hash)

    proposals_created = await session.execute(
        select(Proposal).where(Proposal.created_by.in_(sub_match)),
    )
    proposals_decided = await session.execute(
        select(Proposal).where(Proposal.decided_by.in_(sub_match)),
    )
    proposals_assigned = await session.execute(
        select(Proposal).where(Proposal.assigned_to.in_(sub_match)),
    )
    comments = await session.execute(
        select(ProposalComment).where(ProposalComment.author_sub.in_(sub_match)),
    )
    audit_events = await session.execute(
        select(ProposalAuditEvent).where(
            (ProposalAuditEvent.actor_sub.in_(sub_match))
            | (ProposalAuditEvent.actor_sub_hash == sub_hash),
        ),
    )
    share_requests = await session.execute(
        select(DataShareRequest).where(DataShareRequest.requested_by.in_(sub_match)),
    )
    share_grants = await session.execute(
        select(DataShareGrant).where(DataShareGrant.granted_to_sub.in_(sub_match)),
    )
    share_audit = await session.execute(
        select(DataShareAuditEvent).where(
            (DataShareAuditEvent.actor_sub.in_(sub_match))
            | (DataShareAuditEvent.actor_sub_hash == sub_hash),
        ),
    )

    def _row_to_dict(row: Any) -> dict[str, Any]:
        data = {c.name: getattr(row, c.name) for c in row.__table__.columns}
        return _redact_export_row(data)

    return {
        "user_sub": user_sub,
        "exported_at": datetime.now(UTC).isoformat(),
        "proposals_created": [_row_to_dict(r) for r in proposals_created.scalars().all()],
        "proposals_decided": [_row_to_dict(r) for r in proposals_decided.scalars().all()],
        "proposals_assigned": [_row_to_dict(r) for r in proposals_assigned.scalars().all()],
        "comments": [_row_to_dict(r) for r in comments.scalars().all()],
        "audit_events": [_row_to_dict(r) for r in audit_events.scalars().all()],
        "data_share_requests": [_row_to_dict(r) for r in share_requests.scalars().all()],
        "data_share_grants": [_row_to_dict(r) for r in share_grants.scalars().all()],
        "data_share_audit_events": [_row_to_dict(r) for r in share_audit.scalars().all()],
    }


_REDACTED_NAME_FIELDS = frozenset(
    {
        "requested_by_name",
        "decided_by_name",
        "author_name",
        "actor_name",
        "granted_to_sub",
    },
)


def _redact_export_row(row: dict[str, Any]) -> dict[str, Any]:
    """Remove third-party display identifiers from portable exports."""
    redacted = dict(row)
    for field in _REDACTED_NAME_FIELDS:
        if field in redacted and redacted[field]:
            value = str(redacted[field])
            if not is_pseudonymized_identifier(value):
                redacted[field] = pseudonymize_name(value)
    return redacted


async def anonymize_user(
    session: AsyncSession,
    user_sub: str,
) -> dict[str, int]:
    """Replace all PII with pseudonyms for a user (GDPR Art. 17 right to erasure).

    Returns a summary of affected row counts.
    """
    anonymized_pseudonym = f"deleted_user_{hashlib.sha256(user_sub.encode()).hexdigest()[:10]}"
    counts: dict[str, int] = {}

    # Proposals — created_by
    result = await session.execute(
        select(func.count()).select_from(Proposal).where(Proposal.created_by == user_sub),
    )
    proposals_created = result.scalar_one()
    if proposals_created:
        await session.execute(
            update(Proposal).where(Proposal.created_by == user_sub).values(created_by=anonymized_pseudonym)
        )
    counts["proposals_created"] = proposals_created

    # Proposals — decided_by
    result = await session.execute(
        select(func.count()).select_from(Proposal).where(Proposal.decided_by == user_sub),
    )
    proposals_decided = result.scalar_one()
    if proposals_decided:
        await session.execute(
            update(Proposal).where(Proposal.decided_by == user_sub).values(
                decided_by=anonymized_pseudonym,
                decided_by_name=anonymized_pseudonym,
            )
        )
    counts["proposals_decided"] = proposals_decided

    # Proposals — assigned_to
    result = await session.execute(
        select(func.count()).select_from(Proposal).where(Proposal.assigned_to == user_sub),
    )
    proposals_assigned = result.scalar_one()
    if proposals_assigned:
        await session.execute(
            update(Proposal).where(Proposal.assigned_to == user_sub).values(assigned_to=anonymized_pseudonym)
        )
    counts["proposals_assigned"] = proposals_assigned

    # Comments
    result = await session.execute(
        select(func.count()).select_from(ProposalComment).where(ProposalComment.author_sub == user_sub),
    )
    comments = result.scalar_one()
    if comments:
        await session.execute(
            update(ProposalComment).where(ProposalComment.author_sub == user_sub).values(
                author_sub=anonymized_pseudonym,
                author_name=anonymized_pseudonym,
            )
        )
    counts["comments"] = comments

    # Proposal audit events
    result = await session.execute(
        select(func.count()).select_from(ProposalAuditEvent).where(ProposalAuditEvent.actor_sub == user_sub),
    )
    proposal_audit = result.scalar_one()
    if proposal_audit:
        await session.execute(
            update(ProposalAuditEvent).where(ProposalAuditEvent.actor_sub == user_sub).values(
                actor_sub=anonymized_pseudonym,
                actor_name=anonymized_pseudonym,
            )
        )
    counts["proposal_audit_events"] = proposal_audit

    # Data share requests
    result = await session.execute(
        select(func.count()).select_from(DataShareRequest).where(DataShareRequest.requested_by == user_sub),
    )
    share_requests = result.scalar_one()
    if share_requests:
        await session.execute(
            update(DataShareRequest).where(DataShareRequest.requested_by == user_sub).values(
                requested_by=anonymized_pseudonym,
                requested_by_name=anonymized_pseudonym,
            )
        )
    counts["data_share_requests"] = share_requests

    # Data share grants
    result = await session.execute(
        select(func.count()).select_from(DataShareGrant).where(DataShareGrant.granted_to_sub == user_sub),
    )
    share_grants = result.scalar_one()
    if share_grants:
        await session.execute(
            update(DataShareGrant).where(DataShareGrant.granted_to_sub == user_sub).values(
                granted_to_sub=anonymized_pseudonym,
            )
        )
    counts["data_share_grants"] = share_grants

    # Data share audit events
    result = await session.execute(
        select(func.count()).select_from(DataShareAuditEvent).where(DataShareAuditEvent.actor_sub == user_sub),
    )
    share_audit = result.scalar_one()
    if share_audit:
        await session.execute(
            update(DataShareAuditEvent).where(DataShareAuditEvent.actor_sub == user_sub).values(
                actor_sub=anonymized_pseudonym,
                actor_name=anonymized_pseudonym,
            )
        )
    counts["data_share_audit_events"] = share_audit

    await session.commit()
    logger.info("Anonymized user %s — %s", user_sub, counts)
    return counts


async def purge_expired_grants(session: AsyncSession) -> int:
    """Revoke grants that have passed their expiry date."""
    now = datetime.now(UTC)
    result = await session.execute(
        update(DataShareGrant)
        .where(DataShareGrant.expires_at < now, DataShareGrant.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    count = result.rowcount
    if count:
        logger.info("Purged %d expired data share grants", count)
    return count


async def anonymize_stale_audit_personal_data(
    session: AsyncSession,
    *,
    retention_months: int | None = None,
) -> dict[str, int]:
    """Pseudonymize personal identifiers in audit records older than the retention window."""
    months = retention_months if retention_months is not None else get_retention_months()
    cutoff = datetime.now(UTC) - timedelta(days=months * 30)
    counts: dict[str, int] = {}

    proposal_audit = await session.execute(
        select(ProposalAuditEvent).where(ProposalAuditEvent.created_at < cutoff),
    )
    proposal_updated = 0
    for event in proposal_audit.scalars().all():
        if not event.actor_sub or is_pseudonymized_identifier(event.actor_sub):
            continue
        event.actor_sub = pseudonymize_sub(event.actor_sub)
        event.actor_sub_hash = event.actor_sub
        event.actor_name = pseudonymize_name(event.actor_name or event.actor_sub)
        proposal_updated += 1
    counts["proposal_audit_events"] = proposal_updated

    share_audit = await session.execute(
        select(DataShareAuditEvent).where(DataShareAuditEvent.created_at < cutoff),
    )
    share_updated = 0
    for event in share_audit.scalars().all():
        if not event.actor_sub or is_pseudonymized_identifier(event.actor_sub):
            continue
        event.actor_sub = pseudonymize_sub(event.actor_sub)
        event.actor_sub_hash = event.actor_sub
        event.actor_name = pseudonymize_name(event.actor_name or event.actor_sub)
        share_updated += 1
    counts["data_share_audit_events"] = share_updated

    comments = await session.execute(
        select(ProposalComment).where(ProposalComment.created_at < cutoff),
    )
    comments_updated = 0
    for comment in comments.scalars().all():
        if is_pseudonymized_identifier(comment.author_sub):
            continue
        comment.author_sub = pseudonymize_sub(comment.author_sub)
        comment.author_name = pseudonymize_name(comment.author_name or comment.author_sub)
        comments_updated += 1
    counts["proposal_comments"] = comments_updated

    if any(counts.values()):
        logger.info(
            "Anonymized stale audit personal data (cutoff=%s, months=%d): %s",
            cutoff.isoformat(),
            months,
            counts,
        )
    return counts


async def purge_old_security_audit_events(
    session: AsyncSession,
    *,
    retention_days: int = 365,
    dry_run: bool = False,
) -> int:
    """Delete security access audit rows older than retention_days."""
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    result = await session.execute(
        select(func.count())
        .select_from(SecurityAuditEvent)
        .where(SecurityAuditEvent.created_at < cutoff),
    )
    count = result.scalar_one()
    if count and not dry_run:
        await session.execute(
            delete(SecurityAuditEvent).where(SecurityAuditEvent.created_at < cutoff),
        )
        logger.info("Purged %d security audit events older than %s", count, cutoff.isoformat())
    elif count:
        logger.info(
            "[dry-run] Would purge %d security audit events older than %s",
            count,
            cutoff.isoformat(),
        )
    return count


async def enforce_retention_policies(
    session: AsyncSession,
    *,
    retention_months: int | None = None,
    dry_run: bool = False,
) -> dict[str, int]:
    """Run all automated GDPR retention tasks."""
    months = retention_months if retention_months is not None else get_retention_months()
    if dry_run:
        stale_audit = {"proposal_audit_events": 0, "data_share_audit_events": 0, "proposal_comments": 0}
        expired_grants = 0
    else:
        expired_grants = await purge_expired_grants(session)
        stale_audit = await anonymize_stale_audit_personal_data(
            session,
            retention_months=months,
        )
    security_purged = await purge_old_security_audit_events(
        session,
        retention_days=months * 30,
        dry_run=dry_run,
    )
    if not dry_run:
        await session.commit()
    return {
        "expired_grants_revoked": expired_grants,
        "security_audit_events_purged": security_purged,
        **stale_audit,
    }
