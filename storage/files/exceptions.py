"""Custom exceptions for the Garage / S3 file storage layer."""


class FileStorageError(Exception):
    """Base error for object storage operations."""


class FileStorageNotConfiguredError(FileStorageError):
    """Garage credentials or bucket are missing from the environment."""


class FileStorageNotFoundError(FileStorageError):
    """The requested object key does not exist in the bucket."""


class FileStorageOperationError(FileStorageError):
    """An S3 API call failed."""
