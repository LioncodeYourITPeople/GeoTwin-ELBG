from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from auth.authorization import require_roles
from auth.exceptions import AuthenticationError, AuthorizationError
from auth.models import User
from auth.verifier import KeycloakVerifier, get_verifier

_bearer = HTTPBearer(auto_error=False)


def _auth_error(exc: AuthenticationError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=str(exc),
        headers={"WWW-Authenticate": "Bearer"},
    )


def _forbidden_error(exc: AuthorizationError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=str(exc),
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    verifier: Annotated[KeycloakVerifier, Depends(get_verifier)],
) -> User:
    if credentials is None:
        raise _auth_error(AuthenticationError("Not authenticated"))

    try:
        return verifier.authenticate(credentials.credentials)
    except AuthenticationError as exc:
        raise _auth_error(exc) from exc


async def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    verifier: Annotated[KeycloakVerifier, Depends(get_verifier)],
) -> User | None:
    if credentials is None:
        return None

    try:
        return verifier.authenticate(credentials.credentials)
    except AuthenticationError:
        return None


def require_user_roles(
    *roles: str,
    require_all: bool = False,
) -> Callable[..., User]:
    """FastAPI dependency factory for role-based authorization."""

    role_check = require_roles(*roles, require_all=require_all)

    async def dependency(
        user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        try:
            return role_check(user)
        except AuthorizationError as exc:
            raise _forbidden_error(exc) from exc

    return dependency
