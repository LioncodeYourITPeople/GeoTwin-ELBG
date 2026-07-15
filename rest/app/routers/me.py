import hashlib
from typing import Annotated

from fastapi import APIRouter, Depends

from auth.models import User
from db.gdpr import anonymize_user, export_user_data

from app.dependencies.database import AsyncSessionDep
from app.dependencies.roles import RequireAuthenticated
from app.schemas.user import DataDeletionResponse, DataExportResponse, UserResponse

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def read_current_user(
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> UserResponse:
    return UserResponse(
        sub=user.sub,
        username=user.username,
        email=user.email,
        name=user.name,
        roles=sorted(user.roles),
    )


@router.get("/me/data", response_model=DataExportResponse)
async def export_my_data(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSessionDep,
) -> DataExportResponse:
    data = await export_user_data(session, user.sub)
    return DataExportResponse(**data)


@router.delete("/me", response_model=DataDeletionResponse)
async def delete_my_data(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSessionDep,
) -> DataDeletionResponse:
    counts = await anonymize_user(session, user.sub)
    anon = f"deleted_user_{hashlib.sha256(user.sub.encode()).hexdigest()[:10]}"
    return DataDeletionResponse(
        message="All personal data has been anonymized.",
        anonymized_pseudonym=anon,
        affected_records=counts,
    )


@router.get("/me/export", response_model=DataExportResponse)
async def download_my_data(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSessionDep,
) -> DataExportResponse:
    data = await export_user_data(session, user.sub)
    return DataExportResponse(**data)
