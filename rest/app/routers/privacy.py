"""GDPR data-subject rights (Art. 13–20) — privacy namespace."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from auth.models import User
from db.gdpr import anonymize_user, export_user_data
from db.models.privacy import PrivacyErasureRequest

from app.dependencies.database import AsyncSessionDep
from app.dependencies.roles import RequireAuthenticated
from app.schemas.privacy import (
    ErasureRequestBody,
    ErasureRequestResponse,
    ProcessingInfoResponse,
)
from app.schemas.user import DataExportResponse
from app.services.privacy import processing_info_for_user

router = APIRouter(prefix="/privacy", tags=["privacy"])


@router.get("/me/export", response_model=DataExportResponse)
async def export_my_data(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSessionDep,
) -> DataExportResponse:
    data = await export_user_data(session, user.sub)
    return DataExportResponse(**data)


@router.get("/me/processing-info", response_model=ProcessingInfoResponse)
async def my_processing_info(
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> ProcessingInfoResponse:
    info = processing_info_for_user(roles=sorted(user.roles))
    return ProcessingInfoResponse(**info)


@router.post("/me/erasure-request", response_model=ErasureRequestResponse)
async def request_erasure(
    body: ErasureRequestBody,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSessionDep,
) -> ErasureRequestResponse:
    request_id = str(uuid.uuid4())
    ticket = PrivacyErasureRequest(
        request_id=request_id,
        user_sub=user.sub,
        status="pending",
        reason=body.reason,
    )
    session.add(ticket)
    await session.commit()
    return ErasureRequestResponse(
        request_id=request_id,
        status="pending",
        message=(
            "Erasure request recorded. A coordinator will review it. "
            "For immediate anonymization in GeoTwin, use DELETE /api/me."
        ),
    )
