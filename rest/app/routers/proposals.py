"""Human oversight proposal and notification routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases, pilot_in_scope
from ml.governance.proposals import (
    ProposalWorkflowError,
    add_comment,
    assign_proposal,
    build_transparency,
    create_proposal,
    decide_proposal,
    get_proposal_detail,
    list_audit_events,
    list_notifications,
    list_proposals,
    mark_notification_read,
    unread_notification_count,
)
from ml.governance.seed import seed_demo_proposals

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAuthenticated, RequireOperator
from app.schemas.proposals import (
    AddCommentRequest,
    AssignProposalRequest,
    AuditEventResponse,
    AuditTrailResponse,
    CreateProposalRequest,
    DecideProposalRequest,
    NotificationListResponse,
    NotificationResponse,
    ProposalCommentResponse,
    ProposalDetailResponse,
    ProposalListResponse,
    ProposalResponse,
    SeedProposalsRequest,
    SeedProposalsResponse,
    UnreadCountResponse,
)

router = APIRouter(tags=["governance"])


def _proposal_response(proposal) -> ProposalResponse:
    return ProposalResponse(
        proposal_id=proposal.proposal_id,
        source_type=proposal.source_type,
        source_id=proposal.source_id,
        pilot_case=proposal.pilot_case,
        title=proposal.title,
        summary=proposal.summary,
        status=proposal.status,
        source_payload=proposal.source_payload or {},
        adapted_payload=proposal.adapted_payload,
        transparency=proposal.transparency or {},
        assigned_to=proposal.assigned_to,
        created_by=proposal.created_by,
        decided_by=proposal.decided_by,
        decided_by_name=proposal.decided_by_name,
        decided_at=proposal.decided_at,
        decision_rationale=proposal.decision_rationale,
        created_at=proposal.created_at,
        updated_at=proposal.updated_at,
    )


def _ensure_proposal_in_scope(user: User, proposal) -> None:
    if not pilot_in_scope(proposal.pilot_case, allowed_pilot_cases(user)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal not found",
        )


def _workflow_http_error(exc: ProposalWorkflowError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=str(exc),
    )


@router.get("/proposals", response_model=ProposalListResponse)
async def list_proposals_route(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _user: Annotated[User, Depends(RequireAuthenticated)],
    status_filter: str | None = Query(default=None, alias="status"),
    source_type: str | None = Query(default=None),
    pilot_case: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> ProposalListResponse:
    rows = await list_proposals(
        session,
        status=status_filter,
        source_type=source_type,
        pilot_case=pilot_case,
        limit=limit,
    )
    allowed = set(allowed_pilot_cases(_user))
    scoped = [row for row in rows if row.pilot_case in allowed]
    return ProposalListResponse(proposals=[_proposal_response(row) for row in scoped])


@router.get("/proposals/{proposal_id}", response_model=ProposalDetailResponse)
async def get_proposal_route(
    proposal_id: str,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> ProposalDetailResponse:
    proposal, comments = await get_proposal_detail(session, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    _ensure_proposal_in_scope(_user, proposal)
    return ProposalDetailResponse(
        **_proposal_response(proposal).model_dump(),
        comments=[
            ProposalCommentResponse(
                comment_id=comment.comment_id,
                proposal_id=comment.proposal_id,
                author_sub=comment.author_sub,
                author_name=comment.author_name,
                body=comment.body,
                created_at=comment.created_at,
            )
            for comment in comments
        ],
    )


@router.post("/proposals", response_model=ProposalResponse, status_code=status.HTTP_201_CREATED)
async def create_proposal_route(
    request: CreateProposalRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireOperator)],
) -> ProposalResponse:
    if not pilot_in_scope(request.pilot_case, allowed_pilot_cases(user)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Pilot case '{request.pilot_case}' is not in your scope",
        )
    proposal = await create_proposal(
        session,
        source_type=request.source_type,
        source_id=request.source_id,
        pilot_case=request.pilot_case,
        title=request.title,
        summary=request.summary,
        source_payload=request.source_payload,
        transparency=request.transparency or build_transparency(),
        created_by=user,
    )
    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Proposal already exists for this source",
        )
    return _proposal_response(proposal)


@router.post("/proposals/seed", response_model=SeedProposalsResponse)
async def seed_demo_proposals_route(
    request: SeedProposalsRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireOperator)],
) -> SeedProposalsResponse:
    """Create demo proposals for all three AI source types (pilot/testing)."""
    result = await seed_demo_proposals(session, fresh=request.fresh, created_by=user)
    created_proposals: list[ProposalResponse] = []
    for proposal_id in result["created"]:
        proposal, _comments = await get_proposal_detail(session, proposal_id)
        if proposal is not None:
            created_proposals.append(_proposal_response(proposal))
    return SeedProposalsResponse(
        created=created_proposals,
        skipped_source_ids=result["skipped"],
    )


@router.post("/proposals/{proposal_id}/comments", response_model=ProposalCommentResponse)
async def add_comment_route(
    proposal_id: str,
    request: AddCommentRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> ProposalCommentResponse:
    proposal, _comments = await get_proposal_detail(session, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    _ensure_proposal_in_scope(user, proposal)
    try:
        comment = await add_comment(session, proposal_id, user, request.body)
    except ProposalWorkflowError as exc:
        raise _workflow_http_error(exc) from exc
    return ProposalCommentResponse(
        comment_id=comment.comment_id,
        proposal_id=comment.proposal_id,
        author_sub=comment.author_sub,
        author_name=comment.author_name,
        body=comment.body,
        created_at=comment.created_at,
    )


@router.post("/proposals/{proposal_id}/assign", response_model=ProposalResponse)
async def assign_proposal_route(
    proposal_id: str,
    request: AssignProposalRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireOperator)],
) -> ProposalResponse:
    proposal, _comments = await get_proposal_detail(session, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    _ensure_proposal_in_scope(user, proposal)
    try:
        proposal = await assign_proposal(session, proposal_id, user, request.assignee_sub)
    except ProposalWorkflowError as exc:
        raise _workflow_http_error(exc) from exc
    return _proposal_response(proposal)


@router.post("/proposals/{proposal_id}/decide", response_model=ProposalResponse)
async def decide_proposal_route(
    proposal_id: str,
    request: DecideProposalRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireOperator)],
) -> ProposalResponse:
    proposal, _comments = await get_proposal_detail(session, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    _ensure_proposal_in_scope(user, proposal)
    try:
        proposal = await decide_proposal(
            session,
            proposal_id,
            user,
            request.action,
            request.rationale,
            adapted_payload=request.adapted_payload,
        )
    except ProposalWorkflowError as exc:
        raise _workflow_http_error(exc) from exc
    return _proposal_response(proposal)


@router.get("/proposals/{proposal_id}/audit", response_model=AuditTrailResponse)
async def get_audit_trail_route(
    proposal_id: str,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> AuditTrailResponse:
    proposal, _comments = await get_proposal_detail(session, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    _ensure_proposal_in_scope(_user, proposal)
    events = await list_audit_events(session, proposal_id)
    return AuditTrailResponse(
        events=[
            AuditEventResponse(
                event_id=event.event_id,
                proposal_id=event.proposal_id,
                event_type=event.event_type,
                actor_sub=event.actor_sub,
                actor_name=event.actor_name,
                payload=event.payload or {},
                created_at=event.created_at,
            )
            for event in events
        ],
    )


@router.get("/notifications", response_model=NotificationListResponse)
async def list_notifications_route(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
) -> NotificationListResponse:
    rows = await list_notifications(session, user, unread_only=unread_only, limit=limit)
    return NotificationListResponse(
        notifications=[
            NotificationResponse(
                notification_id=row.notification_id,
                recipient_sub=row.recipient_sub,
                recipient_role=row.recipient_role,
                proposal_id=row.proposal_id,
                notification_type=row.notification_type,
                title=row.title,
                body=row.body,
                read_at=row.read_at,
                created_at=row.created_at,
            )
            for row in rows
        ],
    )


@router.get("/notifications/unread-count", response_model=UnreadCountResponse)
async def unread_count_route(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> UnreadCountResponse:
    count = await unread_notification_count(session, user)
    return UnreadCountResponse(count=count)


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
async def mark_read_route(
    notification_id: str,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> NotificationResponse:
    try:
        notification = await mark_notification_read(session, notification_id, user)
    except ProposalWorkflowError as exc:
        raise _workflow_http_error(exc) from exc
    if notification is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return NotificationResponse(
        notification_id=notification.notification_id,
        recipient_sub=notification.recipient_sub,
        recipient_role=notification.recipient_role,
        proposal_id=notification.proposal_id,
        notification_type=notification.notification_type,
        title=notification.title,
        body=notification.body,
        read_at=notification.read_at,
        created_at=notification.created_at,
    )
