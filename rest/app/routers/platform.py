"""Platform integration status routes."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import can_export_reports
from app.platform_health import check_platform_dependencies
from app.platform_analytics import (
    DEFAULT_ANALYTICS_WINDOW_DAYS,
    PlatformAnalyticsResponse,
    build_platform_analytics,
    resolve_analytics_window_days,
)
from app.platform_overview import PlatformOverviewResponse, build_platform_overview
from app.municipal_reports import (
    MunicipalReportEntry,
    MunicipalReportListResponse,
    export_analytics_csv,
    generate_municipal_report,
    list_municipal_reports,
)
from app.data_health import build_platform_data_health
from app.kpi_evidence import KpiEvidenceResponse, build_kpi_evidence
from app.preflight import build_preflight_report
from sources.data_modeller.catalog import build_geotwin_catalog
from sources.data_modeller.client import DataModellerClient
from sources.data_modeller.config import GEOTWIN_DM_REFERENCE_NAMES
from sources.data_modeller.sync import build_preset_sync_report
from sources.exceptions import SourceNotConfiguredError, SourceOperationError
from db.collected_data_clear import (
    COLLECTED_DATA_CLEAR_PHRASE,
    clear_collected_data,
    preview_collected_data,
)
from app.schemas.data_health import DataHealthResponse
from ml.data_health import DataHealthAction, DataHealthCheck, DataHealthReport, PilotDataCoverage

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAdmin, RequireAuthenticated, RequireOperator
from app.schemas.data_modeller import (
    DataModellerApproveRequest,
    DataModellerApproveResponse,
    DataModellerCatalogItem,
    DataModellerCatalogResponse,
    DataModellerPreviewResponse,
)
from app.schemas.jobs import JobEnqueueResponse
from app.routers.backups import router as backups_router
from tasks.ops import generate_report

router = APIRouter(prefix="/platform", tags=["platform"])
router.include_router(backups_router)


class DataspaceStatus(BaseModel):
    mode: str
    grants_active: int
    status: str
    participant_id: str | None = None
    management_configured: bool | None = None
    detail: str | None = None
    missing: list[str] | None = None


class PlatformStatusResponse(BaseModel):
    dataspace: DataspaceStatus


class PreflightCheckItem(BaseModel):
    id: str
    label: str
    status: Literal["ok", "failed", "not_configured"]
    detail: str | None = None


class PreflightResponse(BaseModel):
    checked_at: str
    checks: list[PreflightCheckItem]


class DataModellerPresetStatusItem(BaseModel):
    reference_name: str
    status: Literal["in_sync", "missing", "drift", "unreachable"]
    detail: str | None = None


class DataModellerStatusResponse(BaseModel):
    configured: bool
    reachable: bool
    presets: list[DataModellerPresetStatusItem]


class CollectedDataPreviewResponse(BaseModel):
    table_counts: dict[str, int]
    total_rows: int
    local_artifact_actions: list[str]


class CollectedDataClearRequest(BaseModel):
    confirm: bool = False
    phrase: str = ""


class CollectedDataClearResponse(BaseModel):
    rows_deleted: int
    tables_truncated: int
    local_artifact_actions: list[str]


@router.get("/status", response_model=PlatformStatusResponse)
async def read_platform_status(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> PlatformStatusResponse:
    status_map = await check_platform_dependencies()
    dataspace = status_map["dataspace"]
    assert isinstance(dataspace, dict)
    return PlatformStatusResponse(dataspace=DataspaceStatus(**dataspace))


@router.get("/preflight", response_model=PreflightResponse)
async def read_platform_preflight(
    _user: Annotated[User, Depends(RequireAdmin)],
) -> PreflightResponse:
    report = await build_preflight_report()
    return PreflightResponse(**report)


@router.get("/data-modeller/status", response_model=DataModellerStatusResponse)
async def read_data_modeller_status(
    _user: Annotated[User, Depends(RequireAdmin)],
) -> DataModellerStatusResponse:
    configured, reachable, presets = await build_preset_sync_report()
    return DataModellerStatusResponse(
        configured=configured,
        reachable=reachable,
        presets=[
            DataModellerPresetStatusItem(
                reference_name=item.reference_name,
                status=item.status,
                detail=item.detail,
            )
            for item in presets
        ],
    )


def _data_modeller_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, SourceNotConfiguredError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, SourceOperationError):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )
    raise exc


def _validate_reference_name(reference_name: str) -> None:
    if reference_name not in GEOTWIN_DM_REFERENCE_NAMES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown reference_name: {reference_name}",
        )


@router.get("/data-modeller/catalog", response_model=DataModellerCatalogResponse)
async def read_data_modeller_catalog(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> DataModellerCatalogResponse:
    try:
        catalog = await build_geotwin_catalog()
    except Exception as exc:  # noqa: BLE001
        raise _data_modeller_http_error(exc) from exc
    if not catalog.configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Data Modeller is not configured",
        )
    return DataModellerCatalogResponse(
        configured=catalog.configured,
        reachable=catalog.reachable,
        items=[
            DataModellerCatalogItem(
                reference_name=item.reference_name,
                name=item.name,
                schema_id=item.schema_id,
                is_approved=item.is_approved,
                evaluation_score=item.evaluation_score,
                sync_status=item.sync_status,
                sync_detail=item.sync_detail,
            )
            for item in catalog.items
        ],
    )


@router.get(
    "/data-modeller/schemas/{reference_name}/preview",
    response_model=DataModellerPreviewResponse,
)
async def preview_data_modeller_schema(
    reference_name: str,
    _user: Annotated[User, Depends(RequireOperator)],
    record_count: int = Query(default=3, ge=1, le=10),
) -> DataModellerPreviewResponse:
    _validate_reference_name(reference_name)
    try:
        client = DataModellerClient()
        schema_id = await client.resolve_schema_id(reference_name)
        if not schema_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Schema not seeded in Data Modeller",
            )
        synthetic = await client.generate_records(schema_id, record_count)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise _data_modeller_http_error(exc) from exc
    return DataModellerPreviewResponse(
        reference_name=reference_name,
        record_count=record_count,
        synthetic_data=synthetic,
    )


@router.put(
    "/data-modeller/schemas/{reference_name}/approve",
    response_model=DataModellerApproveResponse,
)
async def approve_data_modeller_schema(
    reference_name: str,
    body: DataModellerApproveRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
) -> DataModellerApproveResponse:
    _validate_reference_name(reference_name)
    try:
        client = DataModellerClient()
        schema_id = await client.resolve_schema_id(reference_name)
        if not schema_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Schema not seeded in Data Modeller",
            )
        result = await client.approve_schema(schema_id, body.evaluation_score)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise _data_modeller_http_error(exc) from exc
    data = result.get("data") if isinstance(result.get("data"), dict) else result
    is_approved = bool(data.get("isApproved", True)) if isinstance(data, dict) else True
    score = data.get("evaluationScore") if isinstance(data, dict) else body.evaluation_score
    return DataModellerApproveResponse(
        reference_name=reference_name,
        schema_id=schema_id,
        is_approved=is_approved,
        evaluation_score=float(score) if score is not None else float(body.evaluation_score),
    )


@router.get("/collected-data/preview", response_model=CollectedDataPreviewResponse)
async def read_collected_data_preview(
    _user: Annotated[User, Depends(RequireAdmin)],
) -> CollectedDataPreviewResponse:
    preview = await preview_collected_data()
    return CollectedDataPreviewResponse(
        table_counts=preview.table_counts,
        total_rows=preview.total_rows,
        local_artifact_actions=preview.local_artifact_actions,
    )


@router.post("/collected-data/clear", response_model=CollectedDataClearResponse)
async def clear_collected_data_route(
    body: CollectedDataClearRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
) -> CollectedDataClearResponse:
    if not body.confirm or body.phrase.strip() != COLLECTED_DATA_CLEAR_PHRASE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Confirmation required: set confirm=true and phrase={COLLECTED_DATA_CLEAR_PHRASE!r}",
        )
    result = await clear_collected_data()
    return CollectedDataClearResponse(
        rows_deleted=result.rows_deleted,
        tables_truncated=result.tables_truncated,
        local_artifact_actions=result.local_artifact_actions,
    )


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
    days: int = Query(default=DEFAULT_ANALYTICS_WINDOW_DAYS),
) -> PlatformAnalyticsResponse:
    try:
        window_days = resolve_analytics_window_days(days)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await build_platform_analytics(session, user, days=window_days)


@router.get("/kpi-evidence", response_model=KpiEvidenceResponse)
async def read_kpi_evidence(
    user: Annotated[User, Depends(RequireAdmin)],
    session: AsyncSession = Depends(get_async_session),
) -> KpiEvidenceResponse:
    return await build_kpi_evidence(session, user)


def _action_response(action: DataHealthAction):
    from app.schemas.data_health import DataHealthActionResponse

    return DataHealthActionResponse(
        id=action.id,
        label=action.label,
        description=action.description,
        kind=action.kind,
        command=action.command,
        href=action.href,
        api_method=action.api_method,
        api_path=action.api_path,
        min_role=action.min_role,
    )


def _check_response(check: DataHealthCheck):
    from app.schemas.data_health import DataHealthCheckResponse

    return DataHealthCheckResponse(
        id=check.id,
        category=check.category,
        label=check.label,
        status=check.status,
        detail=check.detail,
        current=check.current,
        required=check.required,
        actions=[_action_response(action) for action in check.actions],
    )


def _data_health_response(report: DataHealthReport) -> DataHealthResponse:
    from app.schemas.data_health import DataHealthResponse, PilotDataCoverageResponse

    return DataHealthResponse(
        overall=report.overall,
        checked_at=report.checked_at,
        pilot_cases=list(report.pilot_cases),
        lookback_steps=report.lookback_steps,
        checks=[_check_response(check) for check in report.checks],
        pilots=[
            PilotDataCoverageResponse(
                pilot_case=pilot.pilot_case,
                historized_aq_observations=pilot.historized_aq_observations,
                live_inference_rows=pilot.live_inference_rows,
                dataset_rows=pilot.dataset_rows,
                lstm_lookback_ready=pilot.lstm_lookback_ready,
            )
            for pilot in report.pilots
        ],
        scenario_ready=report.scenario_ready,
        summary=report.summary,
        live_inference_checked=report.live_inference_checked,
    )


@router.get("/data-health", response_model=DataHealthResponse)
async def read_platform_data_health(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> DataHealthResponse:
    report = await build_platform_data_health(session, user)
    return _data_health_response(report)


@router.get("/analytics/export")
async def export_platform_analytics(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    pilot_case: str | None = Query(default=None),
    days: int = Query(default=DEFAULT_ANALYTICS_WINDOW_DAYS),
) -> Response:
    if not can_export_reports(user):
        raise HTTPException(status_code=403, detail="Export not permitted for this role")
    try:
        window_days = resolve_analytics_window_days(days)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        body, filename = await export_analytics_csv(
            session,
            user,
            pilot_case=pilot_case,
            days=window_days,
        )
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


@router.post("/reports/generate")
async def create_municipal_report(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    pilot_case: str | None = Query(default=None),
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> MunicipalReportEntry | JobEnqueueResponse:
    if not can_export_reports(user):
        raise HTTPException(status_code=403, detail="Report generation not permitted")
    if not sync:
        job_id = await generate_report.defer_async(
            pilot_case=pilot_case,
            user_sub=user.sub,
            user_username=user.username or user.sub,
            user_roles=list(user.roles),
        )
        return JobEnqueueResponse(
            job_id=job_id,
            task="reports:generate_report",
            action="generate-report",
        )
    try:
        return await generate_municipal_report(session, user, pilot_case=pilot_case)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
