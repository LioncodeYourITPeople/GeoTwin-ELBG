"""Sovereign cross-pilot data sharing routes (REST + optional EDC bridge)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from auth.keycloak_roles import ROLE_ADMIN
from auth.models import User
from broker.historization import list_observations
from catalog.dcat import DistributionKind, get_dataset
from sharing.access import can_access_dataset, resolve_dataset_access
from sharing.edc.transfer_credentials import (
    TransferCredentialsError,
    transfer_credentials_for_grant,
)
from sharing.workflow import (
    ShareWorkflowError,
    create_share_request,
    decide_share_request,
    get_active_grant,
    get_share_request,
    list_active_grants,
    list_audit_events,
    list_share_requests,
    revoke_grant,
    user_may_obtain_transfer_credentials,
)

from app.dependencies.auth import get_optional_user
from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAuthenticated
from app.schemas.sharing import (
    CreateShareRequestBody,
    DatasetAccessResponse,
    DecideShareRequestBody,
    GrantTransferCredentialsResponse,
    RevokeGrantBody,
    ShareAuditEventResponse,
    ShareAuditListResponse,
    ShareGrantListResponse,
    ShareGrantResponse,
    ShareRequestListResponse,
    ShareRequestResponse,
)

router = APIRouter(prefix="/sharing", tags=["sharing"])


def _request_response(request) -> ShareRequestResponse:
    return ShareRequestResponse(
        request_id=request.request_id,
        dataset_id=request.dataset_id,
        provider_pilot=request.provider_pilot,
        consumer_pilot=request.consumer_pilot,
        requested_by=request.requested_by,
        requested_by_name=request.requested_by_name,
        purpose=request.purpose,
        status=request.status,
        policy_id=request.policy_id,
        odrl_offer=request.odrl_offer or {},
        decided_by=request.decided_by,
        decided_by_name=request.decided_by_name,
        decided_at=request.decided_at,
        decision_rationale=request.decision_rationale,
        created_at=request.created_at,
        updated_at=request.updated_at,
    )


def _grant_response(grant) -> ShareGrantResponse:
    return ShareGrantResponse(
        grant_id=grant.grant_id,
        request_id=grant.request_id,
        dataset_id=grant.dataset_id,
        provider_pilot=grant.provider_pilot,
        consumer_pilot=grant.consumer_pilot,
        granted_to_roles=list(grant.granted_to_roles or []),
        granted_to_sub=grant.granted_to_sub,
        edc_agreement_id=grant.edc_agreement_id,
        edc_asset_id=grant.edc_asset_id,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        created_at=grant.created_at,
    )


def _workflow_http_error(exc: ShareWorkflowError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("/requests", response_model=ShareRequestResponse, status_code=status.HTTP_201_CREATED)
async def post_share_request(
    body: CreateShareRequestBody,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> ShareRequestResponse:
    try:
        request = await create_share_request(
            session,
            user,
            dataset_id=body.dataset_id,
            consumer_pilot=body.consumer_pilot,
            purpose=body.purpose,
        )
    except ShareWorkflowError as exc:
        raise _workflow_http_error(exc) from exc
    return _request_response(request)


@router.get("/requests", response_model=ShareRequestListResponse)
async def get_share_requests(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
) -> ShareRequestListResponse:
    requests = await list_share_requests(session, user, status=status_filter, limit=limit)
    items = [_request_response(item) for item in requests]
    return ShareRequestListResponse(requests=items, total=len(items))


@router.get("/requests/{request_id}", response_model=ShareRequestResponse)
async def read_share_request(
    request_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> ShareRequestResponse:
    request = await get_share_request(session, request_id)
    if request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")
    return _request_response(request)


@router.post("/requests/{request_id}/decide", response_model=ShareRequestResponse)
async def post_decide_share_request(
    request_id: str,
    body: DecideShareRequestBody,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> ShareRequestResponse:
    action = body.action.strip().lower()
    if action not in {"approve", "reject"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="action must be approve or reject")
    try:
        request = await decide_share_request(
            session,
            user,
            request_id=request_id,
            action=action,  # type: ignore[arg-type]
            rationale=body.rationale,
        )
    except ShareWorkflowError as exc:
        raise _workflow_http_error(exc) from exc
    return _request_response(request)


@router.get("/grants", response_model=ShareGrantListResponse)
async def get_share_grants(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    dataset_id: str | None = None,
) -> ShareGrantListResponse:
    grants = await list_active_grants(session, user, dataset_id=dataset_id)
    items = [_grant_response(grant) for grant in grants]
    return ShareGrantListResponse(grants=items, total=len(items))


@router.get(
    "/grants/{grant_id}/transfer-credentials",
    response_model=GrantTransferCredentialsResponse,
)
async def read_grant_transfer_credentials(
    grant_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> GrantTransferCredentialsResponse:
    grant = await get_active_grant(session, grant_id)
    if grant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grant not found")
    if not user_may_obtain_transfer_credentials(user, grant):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not permitted")
    try:
        credentials = transfer_credentials_for_grant(grant)
    except TransferCredentialsError as exc:
        message = str(exc)
        if "not configured" in message.lower():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=message,
            ) from exc
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message) from exc
    return GrantTransferCredentialsResponse(
        grant_id=credentials.grant_id,
        dataset_id=credentials.dataset_id,
        distribution_id=credentials.distribution_id,
        distribution_url=credentials.distribution_url,
        transfer_token=credentials.transfer_token,
        expires_at=credentials.expires_at,
        edc_agreement_id=credentials.edc_agreement_id,
        edc_asset_id=credentials.edc_asset_id,
    )


@router.post("/grants/{grant_id}/revoke", response_model=ShareGrantResponse)
async def post_revoke_grant(
    grant_id: str,
    body: RevokeGrantBody,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> ShareGrantResponse:
    try:
        grant = await revoke_grant(session, user, grant_id=grant_id, rationale=body.rationale)
    except ShareWorkflowError as exc:
        raise _workflow_http_error(exc) from exc
    return _grant_response(grant)


@router.get("/audit", response_model=ShareAuditListResponse)
async def get_share_audit(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    request_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> ShareAuditListResponse:
    if not user.has_role(ROLE_ADMIN):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    events = await list_audit_events(session, request_id=request_id, limit=limit)
    items = [
        ShareAuditEventResponse(
            event_id=event.event_id,
            request_id=event.request_id,
            grant_id=event.grant_id,
            event_type=event.event_type,
            actor_sub=event.actor_sub,
            actor_name=event.actor_name,
            payload=event.payload or {},
            created_at=event.created_at,
        )
        for event in events
    ]
    return ShareAuditListResponse(events=items, total=len(items))


@router.get("/datasets/{dataset_id}/access", response_model=DatasetAccessResponse)
async def read_dataset_access(
    dataset_id: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> DatasetAccessResponse:
    decision = await can_access_dataset(session, user, dataset_id)
    return DatasetAccessResponse(
        dataset_id=dataset_id,
        allowed=decision.allowed,
        reason=decision.reason,
        grant_id=decision.grant_id,
    )


@router.get("/datasets/{dataset_id}/distribution/{distribution_id}")
async def read_protected_distribution(
    dataset_id: str,
    distribution_id: str,
    session: AsyncSession = Depends(get_async_session),
    limit: int = Query(default=50, ge=1, le=200),
    authorization: Annotated[str | None, Header()] = None,
    user: Annotated[User | None, Depends(get_optional_user)] = None,
) -> dict[str, Any]:
    if user is None and not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="authentication_required",
        )
    decision = await resolve_dataset_access(
        session,
        dataset_id,
        user=user,
        authorization=authorization,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=decision.reason,
        )

    dataset = get_dataset(dataset_id)
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    distribution = next((d for d in dataset.distributions if d.id == distribution_id), None)
    if distribution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Distribution not found")
    if distribution.kind != DistributionKind.PROTECTED_API:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Not a protected distribution")

    owner_pilot = dataset.owner_pilot
    entity_type = dataset.ngsi_entity_type
    if distribution.path == "history" and owner_pilot and entity_type:
        rows = await list_observations(
            session,
            entity_type=entity_type,
            pilot_cases=(owner_pilot,),
            limit=limit,
        )
        return {
            "dataset_id": dataset_id,
            "distribution_id": distribution_id,
            "owner_pilot": owner_pilot,
            "items": [
                {
                    "id": row.id,
                    "entity_id": row.entity_id,
                    "entity_type": row.entity_type,
                    "observed_at": row.observed_at.isoformat(),
                    "source": row.source,
                    "created_at": row.created_at.isoformat(),
                    "payload": row.payload,
                }
                for row in rows
            ],
            "total": len(rows),
        }

    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Distribution handler not implemented")
