"""Proposal workflow service — state machine, audit trail, notifications."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE
from auth.models import User
from auth.pilot_scope import allowed_pilot_cases
from db.gdpr import pseudonymize_name, pseudonymize_sub
from db.models.proposal import Proposal, ProposalAuditEvent, ProposalComment, UserNotification
from emails.notifications import schedule_notification_emails

logger = logging.getLogger(__name__)

ProposalStatus = Literal[
    "pending_review",
    "under_review",
    "approved",
    "adapted",
    "rejected",
]
SourceType = Literal["inference_alert", "scenario_run", "sensitivity_study"]
DecisionAction = Literal["approve", "adapt", "reject"]

TERMINAL_STATUSES = frozenset({"approved", "adapted", "rejected"})
OPERATOR_ROLES = frozenset({ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE})

DISCLAIMER_EN = (
    "Statistical estimate — not a physical simulation. "
    "Requires human authorization before any municipal action."
)
DISCLAIMER_EL = (
    "Στατιστική εκτίμηση — όχι φυσική προσομοίωση. "
    "Απαιτείται ανθρώπινη εξουσιοδότηση πριν από οποιαδήποτε δημοτική ενέργεια."
)


class ProposalWorkflowError(ValueError):
    """Invalid proposal workflow transition or input."""


def build_transparency(
    *,
    model_versions: dict[str, Any] | None = None,
    confidence_level: str = "medium",
    confidence_intervals: list[dict[str, Any]] | None = None,
    shap_available: bool = False,
    shap_attributions: list[dict[str, Any]] | None = None,
    shap_method: str | None = None,
) -> dict[str, Any]:
    attributions = [item for item in (shap_attributions or []) if isinstance(item, dict)]
    available = bool(shap_available or attributions)
    if shap_method:
        method = shap_method
    elif attributions:
        methods = sorted(
            {
                str(item.get("method"))
                for item in attributions
                if isinstance(item.get("method"), str) and item.get("method")
            },
        )
        method = methods[0] if len(methods) == 1 else "SHAP feature attribution"
    elif available:
        method = "SHAP feature attribution"
    else:
        method = "SHAP feature attribution (planned)"
    explainability: dict[str, Any] = {
        "shap_available": available,
        "method": method,
    }
    if attributions:
        explainability["attributions"] = attributions
    return {
        "ai_system_role": "advisory",
        "risk_classification": "limited_risk",
        "regulation_refs": ["eu-ai-act"],
        "processing_purpose": (
            "Environmental health risk forecasting and policy scenario support "
            "for municipal operators (advisory only)."
        ),
        "human_oversight_url": "/help/ai-transparency",
        "model_versions": model_versions or {},
        "confidence": {
            "level": confidence_level,
            "intervals": confidence_intervals or [],
        },
        "explainability": explainability,
        "disclaimer": DISCLAIMER_EN,
        "disclaimer_el": DISCLAIMER_EL,
    }


def _display_name(user: User | None) -> str:
    if user is None:
        return "system"
    raw = user.name or user.username or user.sub
    return pseudonymize_name(raw)


async def _append_audit(
    session: AsyncSession,
    proposal_id: str,
    event_type: str,
    *,
    actor: User | None = None,
    payload: dict[str, Any] | None = None,
) -> ProposalAuditEvent:
    event = ProposalAuditEvent(
        event_id=str(uuid.uuid4()),
        proposal_id=proposal_id,
        event_type=event_type,
        actor_sub=pseudonymize_sub(actor.sub) if actor else None,
        actor_sub_hash=pseudonymize_sub(actor.sub) if actor else None,
        actor_name=_display_name(actor) if actor else "system",
        payload=payload or {},
    )
    session.add(event)
    return event


async def _notify_role(
    session: AsyncSession,
    *,
    role: str,
    proposal_id: str,
    notification_type: str,
    title: str,
    body: str,
    pilot_case: str | None,
) -> UserNotification:
    notification = UserNotification(
        notification_id=str(uuid.uuid4()),
        recipient_sub=None,
        recipient_role=role,
        pilot_case=pilot_case,
        proposal_id=proposal_id,
        notification_type=notification_type,
        title=title,
        body=body,
    )
    session.add(notification)
    return notification


async def _notify_user(
    session: AsyncSession,
    *,
    recipient_sub: str,
    proposal_id: str,
    notification_type: str,
    title: str,
    body: str,
    pilot_case: str | None,
) -> UserNotification:
    notification = UserNotification(
        notification_id=str(uuid.uuid4()),
        recipient_sub=recipient_sub,
        recipient_role=None,
        pilot_case=pilot_case,
        proposal_id=proposal_id,
        notification_type=notification_type,
        title=title,
        body=body,
    )
    session.add(notification)
    return notification


async def _notify_operators_new_proposal(
    session: AsyncSession,
    proposal: Proposal,
) -> list[UserNotification]:
    title = f"New proposal: {proposal.title}"
    body = proposal.summary or "An AI output requires human review."
    created: list[UserNotification] = []
    for role in OPERATOR_ROLES:
        created.append(
            await _notify_role(
                session,
                role=role,
                proposal_id=proposal.proposal_id,
                notification_type="proposal_created",
                title=title,
                body=body,
                pilot_case=proposal.pilot_case,
            ),
        )
    return created


def _notification_audience_filter(user: User):
    """Match recipient by user sub or any of their roles."""
    role_clauses = [UserNotification.recipient_sub == user.sub]
    for role in user.roles:
        role_clauses.append(UserNotification.recipient_role == role)
    return or_(*role_clauses)


def _notification_pilot_scope_filter(user: User):
    """Keep notifications in the user's allowed pilot(s).

    New proposal notifications set ``pilot_case`` explicitly. Legacy rows may
    have ``pilot_case IS NULL`` but still reference a proposal — those are
    scoped via the joined proposal's pilot.
    """
    allowed = list(allowed_pilot_cases(user))
    return or_(
        UserNotification.pilot_case.in_(allowed),
        and_(
            UserNotification.pilot_case.is_(None),
            UserNotification.proposal_id.is_not(None),
            Proposal.pilot_case.in_(allowed),
        ),
    )


async def _get_proposal(session: AsyncSession, proposal_id: str) -> Proposal | None:
    result = await session.execute(
        select(Proposal).where(Proposal.proposal_id == proposal_id),
    )
    return result.scalar_one_or_none()


async def _existing_for_source(
    session: AsyncSession,
    source_type: str,
    source_id: str,
) -> Proposal | None:
    result = await session.execute(
        select(Proposal).where(
            Proposal.source_type == source_type,
            Proposal.source_id == source_id,
        ),
    )
    return result.scalar_one_or_none()


def proposal_to_dict(proposal: Proposal, *, include_comments: bool = False) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "proposal_id": proposal.proposal_id,
        "source_type": proposal.source_type,
        "source_id": proposal.source_id,
        "pilot_case": proposal.pilot_case,
        "title": proposal.title,
        "summary": proposal.summary,
        "status": proposal.status,
        "source_payload": proposal.source_payload or {},
        "adapted_payload": proposal.adapted_payload,
        "transparency": proposal.transparency or {},
        "assigned_to": proposal.assigned_to,
        "created_by": proposal.created_by,
        "decided_by": proposal.decided_by,
        "decided_by_name": proposal.decided_by_name,
        "decided_at": proposal.decided_at.isoformat() if proposal.decided_at else None,
        "decision_rationale": proposal.decision_rationale,
        "created_at": proposal.created_at.isoformat() if proposal.created_at else None,
        "updated_at": proposal.updated_at.isoformat() if proposal.updated_at else None,
    }
    if include_comments and hasattr(proposal, "_comments"):
        payload["comments"] = proposal._comments  # type: ignore[attr-defined]
    return payload


async def create_proposal(
    session: AsyncSession,
    *,
    source_type: str,
    source_id: str,
    pilot_case: str,
    title: str,
    summary: str,
    source_payload: dict[str, Any],
    transparency: dict[str, Any] | None = None,
    created_by: User | None = None,
) -> Proposal | None:
    """Create a proposal idempotently. Returns None if one already exists."""
    existing = await _existing_for_source(session, source_type, source_id)
    if existing is not None:
        logger.debug(
            "Proposal already exists for %s/%s",
            source_type,
            source_id,
        )
        return None

    proposal = Proposal(
        proposal_id=str(uuid.uuid4()),
        source_type=source_type,
        source_id=source_id,
        pilot_case=pilot_case,
        title=title,
        summary=summary,
        status="pending_review",
        source_payload=source_payload,
        transparency=transparency or build_transparency(),
        created_by=created_by.sub if created_by else None,
    )
    session.add(proposal)
    await _append_audit(
        session,
        proposal.proposal_id,
        "created",
        actor=created_by,
        payload={"source_type": source_type, "source_id": source_id},
    )
    email_targets = await _notify_operators_new_proposal(session, proposal)
    await session.commit()
    schedule_notification_emails(email_targets)
    await session.refresh(proposal)
    logger.info(
        "Created proposal %s from %s/%s",
        proposal.proposal_id,
        source_type,
        source_id,
    )
    return proposal


async def list_proposals(
    session: AsyncSession,
    *,
    status: str | None = None,
    source_type: str | None = None,
    pilot_case: str | None = None,
    limit: int = 50,
) -> list[Proposal]:
    query = select(Proposal).order_by(Proposal.created_at.desc()).limit(limit)
    if status:
        query = query.where(Proposal.status == status)
    if source_type:
        query = query.where(Proposal.source_type == source_type)
    if pilot_case:
        query = query.where(Proposal.pilot_case == pilot_case)
    result = await session.execute(query)
    return list(result.scalars().all())


async def get_proposal_detail(
    session: AsyncSession,
    proposal_id: str,
) -> tuple[Proposal | None, list[ProposalComment]]:
    proposal = await _get_proposal(session, proposal_id)
    if proposal is None:
        return None, []
    comments_result = await session.execute(
        select(ProposalComment)
        .where(ProposalComment.proposal_id == proposal_id)
        .order_by(ProposalComment.created_at.asc()),
    )
    return proposal, list(comments_result.scalars().all())


async def list_audit_events(
    session: AsyncSession,
    proposal_id: str,
) -> list[ProposalAuditEvent]:
    result = await session.execute(
        select(ProposalAuditEvent)
        .where(ProposalAuditEvent.proposal_id == proposal_id)
        .order_by(ProposalAuditEvent.created_at.asc()),
    )
    return list(result.scalars().all())


async def add_comment(
    session: AsyncSession,
    proposal_id: str,
    user: User,
    body: str,
) -> ProposalComment:
    proposal = await _get_proposal(session, proposal_id)
    if proposal is None:
        raise ProposalWorkflowError("Proposal not found")
    if proposal.status in TERMINAL_STATUSES:
        raise ProposalWorkflowError("Cannot comment on a finalized proposal")

    comment = ProposalComment(
        comment_id=str(uuid.uuid4()),
        proposal_id=proposal_id,
        author_sub=user.sub,
        author_name=_display_name(user),
        body=body.strip(),
    )
    session.add(comment)

    previous_status = proposal.status
    if proposal.status == "pending_review":
        proposal.status = "under_review"

    await _append_audit(
        session,
        proposal_id,
        "comment_added",
        actor=user,
        payload={"comment_id": comment.comment_id, "from_status": previous_status},
    )

    email_targets: list[UserNotification] = []
    if proposal.assigned_to and proposal.assigned_to != user.sub:
        email_targets.append(
            await _notify_user(
                session,
                recipient_sub=proposal.assigned_to,
                proposal_id=proposal_id,
                notification_type="comment_added",
                title=f"New comment on: {proposal.title}",
                body=body[:200],
                pilot_case=proposal.pilot_case,
            ),
        )

    await session.commit()
    schedule_notification_emails(email_targets)
    await session.refresh(comment)
    return comment


async def assign_proposal(
    session: AsyncSession,
    proposal_id: str,
    user: User,
    assignee_sub: str,
) -> Proposal:
    proposal = await _get_proposal(session, proposal_id)
    if proposal is None:
        raise ProposalWorkflowError("Proposal not found")
    if proposal.status in TERMINAL_STATUSES:
        raise ProposalWorkflowError("Cannot assign a finalized proposal")

    previous = proposal.assigned_to
    proposal.assigned_to = assignee_sub
    if proposal.status == "pending_review":
        proposal.status = "under_review"

    await _append_audit(
        session,
        proposal_id,
        "assigned",
        actor=user,
        payload={"from": previous, "to": assignee_sub},
    )
    email_target = await _notify_user(
        session,
        recipient_sub=assignee_sub,
        proposal_id=proposal_id,
        notification_type="proposal_assigned",
        title=f"Assigned to you: {proposal.title}",
        body=proposal.summary or "Please review this AI proposal.",
        pilot_case=proposal.pilot_case,
    )
    await session.commit()
    schedule_notification_emails([email_target])
    await session.refresh(proposal)
    return proposal


async def decide_proposal(
    session: AsyncSession,
    proposal_id: str,
    user: User,
    action: DecisionAction,
    rationale: str,
    adapted_payload: dict[str, Any] | None = None,
) -> Proposal:
    proposal = await _get_proposal(session, proposal_id)
    if proposal is None:
        raise ProposalWorkflowError("Proposal not found")
    if proposal.status in TERMINAL_STATUSES:
        raise ProposalWorkflowError("Proposal is already finalized")
    if not rationale.strip():
        raise ProposalWorkflowError("Decision rationale is required")

    if action == "adapt" and not adapted_payload:
        raise ProposalWorkflowError("adapted_payload is required for adapt action")

    status_map: dict[DecisionAction, ProposalStatus] = {
        "approve": "approved",
        "adapt": "adapted",
        "reject": "rejected",
    }
    previous_status = proposal.status
    new_status = status_map[action]
    proposal.status = new_status
    proposal.decided_by = user.sub
    proposal.decided_by_name = _display_name(user)
    proposal.decided_at = datetime.now(UTC)
    proposal.decision_rationale = rationale.strip()
    if action == "adapt":
        proposal.adapted_payload = adapted_payload

    event_type = "adapted" if action == "adapt" else "status_changed"
    await _append_audit(
        session,
        proposal_id,
        event_type,
        actor=user,
        payload={
            "from_status": previous_status,
            "to_status": new_status,
            "action": action,
            "rationale": rationale.strip(),
        },
    )

    email_targets: list[UserNotification] = []
    if proposal.created_by and proposal.created_by != user.sub:
        email_targets.append(
            await _notify_user(
                session,
                recipient_sub=proposal.created_by,
                proposal_id=proposal_id,
                notification_type="proposal_decided",
                title=f"Proposal {new_status}: {proposal.title}",
                body=rationale.strip()[:200],
                pilot_case=proposal.pilot_case,
            ),
        )

    await session.commit()
    schedule_notification_emails(email_targets)
    await session.refresh(proposal)
    return proposal


async def list_notifications(
    session: AsyncSession,
    user: User,
    *,
    unread_only: bool = False,
    limit: int = 30,
) -> list[UserNotification]:
    query = (
        select(UserNotification)
        .outerjoin(Proposal, UserNotification.proposal_id == Proposal.proposal_id)
        .where(
            _notification_audience_filter(user),
            _notification_pilot_scope_filter(user),
        )
        .order_by(UserNotification.created_at.desc())
        .limit(limit)
    )
    if unread_only:
        query = query.where(UserNotification.read_at.is_(None))
    result = await session.execute(query)
    return list(result.scalars().unique().all())


async def unread_notification_count(session: AsyncSession, user: User) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(UserNotification)
        .outerjoin(Proposal, UserNotification.proposal_id == Proposal.proposal_id)
        .where(
            _notification_audience_filter(user),
            _notification_pilot_scope_filter(user),
            UserNotification.read_at.is_(None),
        ),
    )
    return int(result.scalar_one())


async def mark_notification_read(
    session: AsyncSession,
    notification_id: str,
    user: User,
) -> UserNotification | None:
    result = await session.execute(
        select(UserNotification).where(UserNotification.notification_id == notification_id),
    )
    notification = result.scalar_one_or_none()
    if notification is None:
        return None

    role_clauses = [UserNotification.recipient_sub == user.sub]
    for role in user.roles:
        role_clauses.append(UserNotification.recipient_role == role)

    allowed = (
        notification.recipient_sub == user.sub
        or notification.recipient_role in user.roles
    )
    if not allowed:
        raise ProposalWorkflowError("Notification not accessible")

    notification.read_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(notification)
    return notification


# --- Source-specific proposal builders ---


def _alert_source_id(breach: Any) -> str:
    observed = breach.observed_at.isoformat() if breach.observed_at else "unknown"
    return f"{breach.pilot_case}:{breach.pollutant}:{observed}"


async def create_proposal_from_alert(session: AsyncSession, breach: Any) -> Proposal | None:
    pollutant_label = breach.pollutant.upper()
    pilot_label = breach.pilot_case.replace("_", " ").title()
    title = f"Risk alert: {pollutant_label} threshold breach — {pilot_label}"
    summary = (
        f"{pollutant_label} value {breach.value:.1f} exceeds threshold "
        f"{breach.threshold:.1f} ({breach.risk_level} risk)."
    )
    source_payload = {
        "pilot_case": breach.pilot_case,
        "pollutant": breach.pollutant,
        "value": breach.value,
        "threshold": breach.threshold,
        "risk_level": breach.risk_level,
        "source": breach.source,
        "municipality": breach.municipality,
        "country_code": breach.country_code,
        "longitude": breach.longitude,
        "latitude": breach.latitude,
        "observed_at": breach.observed_at.isoformat() if breach.observed_at else None,
    }
    shap_attr = getattr(breach, "shap_attribution", None)
    attributions = [shap_attr] if isinstance(shap_attr, dict) and shap_attr else []
    if attributions:
        source_payload["explainability"] = {"attributions": attributions}
    shap_method = None
    if attributions:
        shap_method = str(attributions[0].get("method") or "SHAP feature attribution")
    transparency = build_transparency(
        confidence_level=breach.risk_level if breach.risk_level in {"low", "medium", "high"} else "medium",
        shap_available=bool(attributions),
        shap_attributions=attributions,
        shap_method=shap_method,
    )
    return await create_proposal(
        session,
        source_type="inference_alert",
        source_id=_alert_source_id(breach),
        pilot_case=breach.pilot_case,
        title=title,
        summary=summary,
        source_payload=source_payload,
        transparency=transparency,
    )


async def create_proposal_from_scenario_run(
    session: AsyncSession,
    run: Any,
) -> Proposal | None:
    if run.status not in {"success", "partial"} or not run.impacts:
        return None

    pilot_cases = sorted({item.get("pilot_case", "unknown") for item in run.impacts})
    pilot_case = pilot_cases[0] if len(pilot_cases) == 1 else "cross-border"
    title = f"What-if scenario: {run.scenario_name}"
    top_impact = run.impacts[0] if run.impacts else {}
    delta = top_impact.get("delta_pm25")
    summary = (
        f"Scenario run produced {len(run.impacts)} impact estimate(s). "
        f"Top PM2.5 delta: {delta:.2f} µg/m³."
        if isinstance(delta, (int, float))
        else f"Scenario run produced {len(run.impacts)} impact estimate(s)."
    )
    source_payload = {
        "run_id": run.run_id,
        "scenario_name": run.scenario_name,
        "scenario_definition": run.scenario_definition,
        "impacts": run.impacts,
        "baseline_metrics": run.baseline_metrics,
        "scenario_metrics": run.scenario_metrics,
        "model_versions": run.model_versions,
        "status": run.status,
    }
    transparency = build_transparency(model_versions=run.model_versions or {})
    return await create_proposal(
        session,
        source_type="scenario_run",
        source_id=run.run_id,
        pilot_case=pilot_case,
        title=title,
        summary=summary,
        source_payload=source_payload,
        transparency=transparency,
    )


async def create_proposal_from_sensitivity_study(
    session: AsyncSession,
    study: Any,
) -> Proposal | None:
    if study.status not in {"success", "partial"} or not study.rankings:
        return None

    problem = study.problem or {}
    pilot_cases = problem.get("pilot_cases") or ["nestos"]
    pilot_case = pilot_cases[0] if isinstance(pilot_cases, list) and pilot_cases else "nestos"
    top = study.rankings[0]
    title = f"Sensitivity recommendation: {study.name}"
    summary_text = (study.summary or {}).get("headline") or (
        f"Top policy lever: {top.get('label', top.get('factor_id', 'unknown'))}."
    )
    source_payload = {
        "study_id": study.study_id,
        "name": study.name,
        "rankings": study.rankings[:5],
        "quantified_impacts": study.quantified_impacts,
        "summary": study.summary,
        "problem": study.problem or {},
        "status": study.status,
    }

    confidence_intervals: list[dict[str, Any]] = []
    top_intervals = top.get("impact_intervals", []) if isinstance(top, dict) else []
    for iv in top_intervals:
        if isinstance(iv, dict):
            confidence_intervals.append({
                "metric": iv.get("metric"),
                "factor_id": top.get("factor_id"),
                "label": top.get("label"),
                "point": iv.get("point"),
                "lower": iv.get("lower"),
                "upper": iv.get("upper"),
                "level": iv.get("level", 0.95),
            })

    if confidence_intervals:
        rel_widths = []
        for ci in confidence_intervals:
            point = abs(ci.get("point") or 0.0)
            if point > 0:
                width = abs((ci.get("upper") or 0.0) - (ci.get("lower") or 0.0))
                rel_widths.append(width / point)
        avg_width = sum(rel_widths) / len(rel_widths) if rel_widths else 1.0
        if avg_width < 0.3:
            ci_level = "high"
        elif avg_width < 0.6:
            ci_level = "medium"
        else:
            ci_level = "low"
    else:
        ci_level = "medium"

    transparency = build_transparency(
        confidence_level=ci_level,
        confidence_intervals=confidence_intervals,
    )
    return await create_proposal(
        session,
        source_type="sensitivity_study",
        source_id=study.study_id,
        pilot_case=pilot_case,
        title=title,
        summary=summary_text,
        source_payload=source_payload,
        transparency=transparency,
    )


def create_proposal_from_alert_sync(breach: Any) -> Proposal | None:
    from ml.data.async_bridge import run_with_db

    async def _create(session: AsyncSession) -> Proposal | None:
        return await create_proposal_from_alert(session, breach)

    try:
        return run_with_db(_create)
    except Exception as exc:
        logger.warning("Could not create proposal from alert: %s", exc)
        return None


def create_proposal_from_scenario_run_sync(run: Any) -> Proposal | None:
    from ml.data.async_bridge import run_with_db

    async def _create(session: AsyncSession) -> Proposal | None:
        return await create_proposal_from_scenario_run(session, run)

    try:
        return run_with_db(_create)
    except Exception as exc:
        logger.warning("Could not create proposal from scenario run: %s", exc)
        return None


def create_proposal_from_sensitivity_study_sync(study: Any) -> Proposal | None:
    from ml.data.async_bridge import run_with_db

    async def _create(session: AsyncSession) -> Proposal | None:
        return await create_proposal_from_sensitivity_study(session, study)

    try:
        return run_with_db(_create)
    except Exception as exc:
        logger.warning("Could not create proposal from sensitivity study: %s", exc)
        return None
