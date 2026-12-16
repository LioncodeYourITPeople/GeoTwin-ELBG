"""Municipal PointOfInterest CRUD for dashboard operators."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import operator_home_pilot
from broker.municipal_poi import MunicipalPoiError, format_municipal_pois_csv
from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireOperator
from app.municipal_pois import (
    MunicipalPoiServiceError,
    create_municipal_poi,
    delete_municipal_poi,
    get_municipal_poi,
    import_municipal_pois_from_csv,
    list_municipal_pois,
    update_municipal_poi,
)
from app.schemas.municipal_pois import (
    CreateMunicipalPoiBody,
    MunicipalPoiImportResponse,
    MunicipalPoiItem,
    MunicipalPoiListResponse,
    MunicipalPoiMutationResponse,
    UpdateMunicipalPoiBody,
)

router = APIRouter(prefix="/municipal/pois", tags=["municipal-pois"])

_MUNICIPAL_CSV_MAX_BYTES = 1_000_000


def _http_error(exc: MunicipalPoiError | MunicipalPoiServiceError) -> HTTPException:
    if isinstance(exc, MunicipalPoiError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if "disabled" in str(exc).lower():
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


@router.get("", response_model=MunicipalPoiListResponse)
async def get_municipal_pois(
    user: Annotated[User, Depends(RequireOperator)],
    session: AsyncSession = Depends(get_async_session),
) -> MunicipalPoiListResponse:
    try:
        items = await list_municipal_pois(session, user)
    except MunicipalPoiServiceError as exc:
        raise _http_error(exc) from exc
    return MunicipalPoiListResponse(
        items=[MunicipalPoiItem(**row) for row in items],
        total=len(items),
    )


@router.get("/export")
async def export_municipal_pois_csv(
    user: Annotated[User, Depends(RequireOperator)],
    session: AsyncSession = Depends(get_async_session),
) -> Response:
    try:
        items = await list_municipal_pois(session, user)
    except MunicipalPoiServiceError as exc:
        raise _http_error(exc) from exc
    pilot = operator_home_pilot(user)
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    filename = f"facilities-{pilot}-{stamp}.csv"
    body = format_municipal_pois_csv(items)
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{reference:path}", response_model=MunicipalPoiItem)
async def read_municipal_poi(
    reference: str,
    user: Annotated[User, Depends(RequireOperator)],
) -> MunicipalPoiItem:
    try:
        row = await get_municipal_poi(user, reference)
    except MunicipalPoiError as exc:
        if "not" in str(exc).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        raise _http_error(exc) from exc
    except MunicipalPoiServiceError as exc:
        raise _http_error(exc) from exc
    return MunicipalPoiItem(**row)


@router.post("", response_model=MunicipalPoiItem, status_code=status.HTTP_201_CREATED)
async def post_municipal_poi(
    body: CreateMunicipalPoiBody,
    user: Annotated[User, Depends(RequireOperator)],
    session: AsyncSession = Depends(get_async_session),
) -> MunicipalPoiItem:
    try:
        row = await create_municipal_poi(
            session,
            user,
            name=body.name,
            facility_type=body.facility_type,
            longitude=body.longitude,
            latitude=body.latitude,
        )
    except (MunicipalPoiError, MunicipalPoiServiceError) as exc:
        raise _http_error(exc) from exc
    return MunicipalPoiItem(**row)


@router.post("/import", response_model=MunicipalPoiImportResponse)
async def import_municipal_pois_csv(
    user: Annotated[User, Depends(RequireOperator)],
    session: AsyncSession = Depends(get_async_session),
    file: UploadFile = File(...),
) -> MunicipalPoiImportResponse:
    raw = await file.read(_MUNICIPAL_CSV_MAX_BYTES + 1)
    if len(raw) > _MUNICIPAL_CSV_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file exceeds 1 MB limit",
        )
    try:
        csv_text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must be UTF-8 encoded",
        ) from exc
    try:
        result = await import_municipal_pois_from_csv(session, user, csv_text)
    except (MunicipalPoiError, MunicipalPoiServiceError) as exc:
        raise _http_error(exc) from exc
    return MunicipalPoiImportResponse(**result)


@router.patch("/{reference:path}", response_model=MunicipalPoiItem)
async def patch_municipal_poi(
    reference: str,
    body: UpdateMunicipalPoiBody,
    user: Annotated[User, Depends(RequireOperator)],
    session: AsyncSession = Depends(get_async_session),
) -> MunicipalPoiItem:
    try:
        row = await update_municipal_poi(
            session,
            user,
            reference,
            name=body.name,
            facility_type=body.facility_type,
            longitude=body.longitude,
            latitude=body.latitude,
        )
    except MunicipalPoiError as exc:
        if "not" in str(exc).lower() or "outside" in str(exc).lower():
            status_code = status.HTTP_404_NOT_FOUND if "not a municipal" in str(exc).lower() else status.HTTP_400_BAD_REQUEST
            raise HTTPException(status_code=status_code, detail=str(exc)) from exc
        raise _http_error(exc) from exc
    except MunicipalPoiServiceError as exc:
        raise _http_error(exc) from exc
    return MunicipalPoiItem(**row)


@router.delete("/{reference:path}", response_model=MunicipalPoiMutationResponse)
async def remove_municipal_poi(
    reference: str,
    user: Annotated[User, Depends(RequireOperator)],
    session: AsyncSession = Depends(get_async_session),
) -> MunicipalPoiMutationResponse:
    try:
        entity_id = await delete_municipal_poi(session, user, reference)
    except MunicipalPoiError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MunicipalPoiServiceError as exc:
        raise _http_error(exc) from exc
    return MunicipalPoiMutationResponse(entity_id=entity_id, status="deleted")