from collections.abc import Callable
from typing import TypeVar

from auth.exceptions import AuthorizationError
from auth.models import User

T = TypeVar("T")


def require_roles(
    *roles: str,
    require_all: bool = False,
) -> Callable[[User], User]:
    """Return a callable that asserts the user has the given Keycloak roles."""

    def check(user: User) -> User:
        if require_all:
            allowed = user.has_all_roles(*roles)
        else:
            allowed = user.has_any_role(*roles)

        if not allowed:
            raise AuthorizationError(
                f"Requires role(s): {', '.join(roles)}",
                roles=roles,
            )
        return user

    return check
