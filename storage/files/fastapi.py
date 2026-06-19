from fastapi import HTTPException, status

from files.exceptions import (
    FileStorageError,
    FileStorageNotConfiguredError,
    FileStorageNotFoundError,
    FileStorageOperationError,
)


def file_storage_http_exception(exc: FileStorageError) -> HTTPException:
    if isinstance(exc, FileStorageNotConfiguredError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, FileStorageNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    if isinstance(exc, FileStorageOperationError):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=str(exc),
    )
