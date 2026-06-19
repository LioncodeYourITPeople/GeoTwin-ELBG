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
