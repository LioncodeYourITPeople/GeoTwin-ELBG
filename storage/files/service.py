import asyncio
from collections.abc import AsyncIterator
from typing import Any

from botocore.exceptions import ClientError

from files.client import create_s3_client
from files.config import GarageSettings, build_public_object_url, get_garage_settings
from files.exceptions import (
    FileStorageNotConfiguredError,
    FileStorageNotFoundError,
    FileStorageOperationError,
)
from files.schemas import StoredObjectMetadata


def garage_is_configured(settings: GarageSettings | None = None) -> bool:
    return (settings or get_garage_settings()).is_configured


def _require_configured(settings: GarageSettings) -> None:
    if not settings.is_configured:
        raise FileStorageNotConfiguredError(
            "Garage is not configured (set GARAGE_ACCESS_KEY, GARAGE_SECRET_KEY, GARAGE_BUCKET)",
        )


def _client_error_message(exc: ClientError) -> str:
    error = exc.response.get("Error", {})
    code = error.get("Code", "Unknown")
    message = error.get("Message", str(exc))
    return f"{code}: {message}"


def _is_not_found(exc: ClientError) -> bool:
    code = exc.response.get("Error", {}).get("Code", "")
    return code in {"NoSuchKey", "404", "NotFound", "NoSuchBucket"}


async def ping_garage(settings: GarageSettings | None = None) -> None:
    """Verify connectivity and bucket access."""
    cfg = settings or get_garage_settings()
    _require_configured(cfg)
    client = create_s3_client(cfg)

    def _head() -> None:
        client.head_bucket(Bucket=cfg.garage_bucket)

    try:
        await asyncio.to_thread(_head)
    except ClientError as exc:
        if _is_not_found(exc):
            raise FileStorageNotFoundError(
                f"Garage bucket '{cfg.garage_bucket}' was not found",
            ) from exc
        raise FileStorageOperationError(
            f"Garage health check failed: {_client_error_message(exc)}",
        ) from exc


async def upload_object(
    storage_key: str,
    body: bytes,
    content_type: str,
    *,
    settings: GarageSettings | None = None,
) -> StoredObjectMetadata:
    cfg = settings or get_garage_settings()
    _require_configured(cfg)
    client = create_s3_client(cfg)
    key = storage_key.lstrip("/")

    def _put() -> None:
        client.put_object(
            Bucket=cfg.garage_bucket,
            Key=key,
            Body=body,
            ContentType=content_type,
        )

    try:
        await asyncio.to_thread(_put)
    except ClientError as exc:
        raise FileStorageOperationError(
            f"Garage upload failed: {_client_error_message(exc)}",
        ) from exc

    return StoredObjectMetadata(
        key=key,
        content_type=content_type,
        content_length=len(body),
        public_url=build_public_object_url(key, cfg),
    )


async def delete_object(
    storage_key: str,
    *,
    settings: GarageSettings | None = None,
) -> None:
    cfg = settings or get_garage_settings()
    if not cfg.is_configured:
        return

    client = create_s3_client(cfg)
    key = storage_key.lstrip("/")

    def _delete() -> None:
        client.delete_object(Bucket=cfg.garage_bucket, Key=key)

    try:
        await asyncio.to_thread(_delete)
    except ClientError as exc:
        raise FileStorageOperationError(
            f"Garage delete failed: {_client_error_message(exc)}",
        ) from exc


async def object_exists(
    storage_key: str,
    *,
    settings: GarageSettings | None = None,
) -> bool:
    cfg = settings or get_garage_settings()
    if not cfg.is_configured:
        return False

    client = create_s3_client(cfg)
    key = storage_key.lstrip("/")

    def _head() -> bool:
        try:
            client.head_object(Bucket=cfg.garage_bucket, Key=key)
            return True
        except ClientError as exc:
            if _is_not_found(exc):
                return False
            raise

    try:
        return await asyncio.to_thread(_head)
    except ClientError as exc:
        raise FileStorageOperationError(
            f"Garage head_object failed: {_client_error_message(exc)}",
        ) from exc


async def get_object_bytes(
    storage_key: str,
    *,
    settings: GarageSettings | None = None,
) -> StoredObjectMetadata:
    metadata, chunks = await get_object_stream(storage_key, settings=settings)
    body = b"".join([chunk async for chunk in chunks])
    return StoredObjectMetadata(
        key=metadata["key"],
        content_type=metadata["content_type"],
        content_length=metadata.get("content_length"),
        public_url=build_public_object_url(metadata["key"], settings),
    )


async def list_objects_by_prefix(
    prefix: str,
    *,
    limit: int | None = 200,
    settings: GarageSettings | None = None,
) -> list[StoredObjectMetadata]:
    """List object keys under a prefix with public browser URLs."""
    cfg = settings or get_garage_settings()
    _require_configured(cfg)
    client = create_s3_client(cfg)
    normalized = prefix.strip("/")
    list_prefix = f"{normalized}/" if normalized else ""

    def _list() -> list[StoredObjectMetadata]:
        paginator = client.get_paginator("list_objects_v2")
        items: list[StoredObjectMetadata] = []
        for page in paginator.paginate(Bucket=cfg.garage_bucket, Prefix=list_prefix):
            for entry in page.get("Contents", []):
                key = entry.get("Key")
                if not key or key.endswith("/"):
                    continue
                items.append(
                    StoredObjectMetadata(
                        key=key,
                        content_type="application/octet-stream",
                        content_length=entry.get("Size"),
                        public_url=build_public_object_url(key, cfg),
                    ),
                )
                if limit is not None and len(items) >= limit:
                    return items
        return items

    try:
        return await asyncio.to_thread(_list)
    except ClientError as exc:
        if _is_not_found(exc):
            return []
        raise FileStorageOperationError(
            f"Garage list failed: {_client_error_message(exc)}",
        ) from exc


async def get_object_stream(
    storage_key: str,
    *,
    settings: GarageSettings | None = None,
) -> tuple[dict[str, Any], AsyncIterator[bytes]]:
    cfg = settings or get_garage_settings()
    _require_configured(cfg)
    client = create_s3_client(cfg)
    key = storage_key.lstrip("/")

    def _get() -> dict[str, Any]:
        return client.get_object(Bucket=cfg.garage_bucket, Key=key)

    try:
        response = await asyncio.to_thread(_get)
    except ClientError as exc:
        if _is_not_found(exc):
            raise FileStorageNotFoundError(f"Object not found: {key}") from exc
        raise FileStorageOperationError(
            f"Garage download failed: {_client_error_message(exc)}",
        ) from exc

    body = response["Body"]

    async def iterator() -> AsyncIterator[bytes]:
        try:
            while True:
                chunk = await asyncio.to_thread(body.read, 1024 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            body.close()

    metadata = {
        "key": key,
        "content_type": response.get("ContentType", "application/octet-stream"),
        "content_length": response.get("ContentLength"),
    }
    return metadata, iterator()
