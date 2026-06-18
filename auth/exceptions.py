class AuthError(Exception):
    """Base authentication/authorization error."""


class AuthenticationError(AuthError):
    """Raised when the caller is not authenticated."""


class AuthorizationError(AuthError):
    """Raised when the caller lacks required permissions."""

    def __init__(self, message: str = "Insufficient permissions", *, roles: tuple[str, ...] = ()):
        super().__init__(message)
        self.roles = roles
