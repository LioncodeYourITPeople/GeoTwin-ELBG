"""Garage object storage probe and object IO."""

from __future__ import annotations

from typing import Any

from adapter import BinaryResult, FileHead, NoContent, TmContext, TwinError
from files.exceptions import FileStorageError
from files.fastapi import file_storage_http_exception
from files.service import (
    delete_object,
    garage_is_configured,
    get_object_stream,
    object_exists,
    upload_object,
)
from sharing.access import can_access_storage_key

from app.tm.deps import require_admin, require_operator, require_user, tm_session


def _require_garage() -> None:
    if not garage_is_configured():
        raise TwinError(503, "unavailable", "Garage object storage is not configured")


class Files:
    async def probe(self, ctx: TmContext) -> dict[str, Any]:
        require_user(ctx)
        configured = garage_is_configured()
        return {
            "status": "ok" if configured else "degraded",
            "configured": configured,
        }

    async def head(self, ctx: TmContext, storage_key: str) -> FileHead:
        user = require_user(ctx)
        _require_garage()
        async with tm_session() as session:
            decision = await can_access_storage_key(session, user, storage_key)
        if not decision.allowed:
            raise TwinError(403, "forbidden", decision.reason or "Access denied")
        try:
            exists = await object_exists(storage_key)
        except FileStorageError as exc:
            raise file_storage_http_exception(exc) from exc
        if not exists:
            raise TwinError(404, "not_found", "Object not found")
        return FileHead()

    async def get(self, ctx: TmContext, storage_key: str) -> BinaryResult:
        user = require_user(ctx)
        _require_garage()
        async with tm_session() as session:
            decision = await can_access_storage_key(session, user, storage_key)
        if not decision.allowed:
            raise TwinError(403, "forbidden", decision.reason or "Access denied")
        try:
            metadata, chunks = await get_object_stream(storage_key)
        except FileStorageError as exc:
            raise file_storage_http_exception(exc) from exc
        content = b"".join([chunk async for chunk in chunks])
        return BinaryResult(
            content,
            media_type=metadata["content_type"],
            headers={
                "Content-Length": str(len(content)),
                "X-Storage-Key": metadata["key"],
            },
        )

    async def put(self, ctx: TmContext, storage_key: str) -> Any:
        require_operator(ctx)
        _require_garage()
        body = ctx.raw_body or b""
        try:
            return await upload_object(storage_key, body, "application/octet-stream")
        except FileStorageError as exc:
            raise file_storage_http_exception(exc) from exc

    async def delete(self, ctx: TmContext, storage_key: str) -> NoContent:
        require_admin(ctx)
        _require_garage()
        try:
            await delete_object(storage_key)
        except FileStorageError as exc:
            raise file_storage_http_exception(exc) from exc
        return NoContent()
