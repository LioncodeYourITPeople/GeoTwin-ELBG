"""Garage object storage routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from files.exceptions import FileStorageError
from files.fastapi import file_storage_http_exception
from files.schemas import StoredObjectMetadata
from files.service import (
    delete_object,
    garage_is_configured,
    get_object_stream,
    object_exists,
    upload_object,
)
from sharing.access import can_access_storage_key

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAdmin, RequireAuthenticated, RequireOperator

router = APIRouter(prefix="/files", tags=["files"])


def _require_garage() -> None:
    if not garage_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Garage object storage is not configured",
        )


@router.head("/{storage_key:path}")
async def head_object(
    storage_key: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> None:
    _require_garage()
    decision = await can_access_storage_key(session, user, storage_key)
    if not decision.allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=decision.reason)
    try:
        exists = await object_exists(storage_key)
    except FileStorageError as exc:
        raise file_storage_http_exception(exc) from exc
    if not exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Object not found")


@router.get("/{storage_key:path}")
async def download_object(
    storage_key: str,
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
) -> StreamingResponse:
    _require_garage()
    decision = await can_access_storage_key(session, user, storage_key)
    if not decision.allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=decision.reason)
    try:
        metadata, chunks = await get_object_stream(storage_key)
    except FileStorageError as exc:
        raise file_storage_http_exception(exc) from exc

    async def body() -> bytes:
        return b"".join([chunk async for chunk in chunks])

    content = await body()
    return StreamingResponse(
        iter([content]),
        media_type=metadata["content_type"],
        headers={
            "Content-Length": str(len(content)),
            "X-Storage-Key": metadata["key"],
        },
    )


@router.put("/{storage_key:path}", response_model=StoredObjectMetadata)
async def upload_object_route(
    storage_key: str,
    request: Request,
    _user: Annotated[User, Depends(RequireOperator)],
    content_type: str = Header(default="application/octet-stream"),
) -> StoredObjectMetadata:
    _require_garage()
    body = await request.body()
    try:
        return await upload_object(storage_key, body, content_type)
    except FileStorageError as exc:
        raise file_storage_http_exception(exc) from exc


@router.delete("/{storage_key:path}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_object(
    storage_key: str,
    _user: Annotated[User, Depends(RequireAdmin)],
) -> None:
    _require_garage()
    try:
        await delete_object(storage_key)
    except FileStorageError as exc:
        raise file_storage_http_exception(exc) from exc
