"""Platform integration status routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import can_export_reports
from app.platform_health import DependencyStatus, check_platform_dependencies
from app.platform_analytics import PlatformAnalyticsResponse, build_platform_analytics
from app.platform_overview import PlatformOverviewResponse, build_platform_overview
from app.municipal_reports import (
    MunicipalReportEntry,
    MunicipalReportListResponse,
    export_analytics_csv,
    generate_municipal_report,
    list_municipal_reports,
)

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


@router.get("/analytics", response_model=PlatformAnalyticsResponse)
async def read_platform_analytics(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> PlatformAnalyticsResponse:
    return await build_platform_analytics(session, user)


@router.get("/analytics/export")
async def export_platform_analytics(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    pilot_case: str | None = Query(default=None),
) -> Response:
    if not can_export_reports(user):
        raise HTTPException(status_code=403, detail="Export not permitted for this role")
    try:
        body, filename = await export_analytics_csv(session, user, pilot_case=pilot_case)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    return Response(
        content=body,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports", response_model=MunicipalReportListResponse)
async def read_municipal_reports(
    user: Annotated[User, Depends(RequireAuthenticated)],
    pilot_case: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> MunicipalReportListResponse:
    return await list_municipal_reports(user, pilot_case=pilot_case, limit=limit)


@router.post("/reports/generate", response_model=MunicipalReportEntry)
async def create_municipal_report(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    pilot_case: str | None = Query(default=None),
) -> MunicipalReportEntry:
    if not can_export_reports(user):
        raise HTTPException(status_code=403, detail="Report generation not permitted")
    try:
        return await generate_municipal_report(session, user, pilot_case=pilot_case)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
