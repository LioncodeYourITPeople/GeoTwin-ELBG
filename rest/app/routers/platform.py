"""Platform integration status routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from app.platform_health import DependencyStatus, check_platform_dependencies
from app.platform_overview import PlatformOverviewResponse, build_platform_overview

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAuthenticated

router = APIRouter(prefix="/platform", tags=["platform"])


class PlatformStatusResponse(BaseModel):
    edc: DependencyStatus


@router.get("/status", response_model=PlatformStatusResponse)
async def read_platform_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> PlatformStatusResponse:
    status_map = await check_platform_dependencies()
    return PlatformStatusResponse(**status_map)


@router.get("/overview", response_model=PlatformOverviewResponse)
async def read_platform_overview(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> PlatformOverviewResponse:
    return await build_platform_overview(session)
