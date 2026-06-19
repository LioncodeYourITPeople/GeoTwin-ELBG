from fastapi import HTTPException, status

from broker.exceptions import (
    BrokerConflictError,
    BrokerError,
    BrokerNotConfiguredError,
    BrokerNotFoundError,
    BrokerOperationError,
)


def broker_http_exception(exc: BrokerError) -> HTTPException:
    if isinstance(exc, BrokerNotConfiguredError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, BrokerNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    if isinstance(exc, BrokerConflictError):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    if isinstance(exc, BrokerOperationError):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=str(exc),
    )
