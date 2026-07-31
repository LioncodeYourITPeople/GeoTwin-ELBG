"""Custom exceptions for external data source integrations."""


class SourceError(Exception):
    """Base error for data source operations."""


class SourceNotConfiguredError(SourceError):
    """Required credentials or base URL for a source are missing."""


class SourceAuthError(SourceError):
    """Authentication to an external source failed."""


class SourceNotFoundError(SourceError):
    """The requested resource does not exist at the source."""


class SourceOperationError(SourceError):
    """An external API call failed."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: float | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after
        self.retryable = retryable
