"""Custom exceptions for the NGSI-LD context broker layer."""


class BrokerError(Exception):
    """Base error for context broker operations."""


class BrokerNotConfiguredError(BrokerError):
    """Scorpio URL is missing or the broker integration is disabled."""


class BrokerNotFoundError(BrokerError):
    """The requested entity or subscription does not exist."""


class BrokerConflictError(BrokerError):
    """The request conflicts with an existing broker resource."""


class BrokerOperationError(BrokerError):
    """An NGSI-LD API call failed."""
