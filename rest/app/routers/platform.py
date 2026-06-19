"""Platform integration status routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from auth.models import User
from app.platform_health import DependencyStatus, check_platform_dependencies

from app.dependencies.roles import RequireAuthenticated

router = APIRouter(prefix="/platform", tags=["platform"])


class PlatformStatusResponse(BaseModel):
    ckan: DependencyStatus
    edc: DependencyStatus


@router.get("/status", response_model=PlatformStatusResponse)
async def read_platform_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> PlatformStatusResponse:
    status_map = await check_platform_dependencies()
    return PlatformStatusResponse(**status_map)
