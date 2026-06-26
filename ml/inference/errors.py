"""Exceptions for production ML inference."""


class InferenceError(RuntimeError):
    """Base error for inference pipeline failures."""


class ModelNotFoundError(InferenceError):
    """Raised when a required model artifact is missing."""


class InsufficientDataError(InferenceError):
    """Raised when live data cannot form inference windows."""
