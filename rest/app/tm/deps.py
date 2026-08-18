"""Auth, session, role, and query helpers for Twin Manager handlers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from adapter import TmContext, TwinError
from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE
from auth.models import User
from db.session import AsyncSessionLocal

from app.dependencies.roles import RequireAuthenticated

_tm_request_path: ContextVar[str] = ContextVar("tm_request_path", default="")


async def tm_authenticate(
    request: Request,
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> User:
    """FastAPI dependency injected into adapter-protected routes as ``ctx.user``."""
    _tm_request_path.set(request.url.path)
    return user


def tm_request_path() -> str:
    """Path of the in-flight Twin Manager request (empty outside a request)."""
    return _tm_request_path.get()


@asynccontextmanager
async def tm_session() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session


def require_user(ctx: TmContext) -> User:
    if ctx.user is None:
        raise TwinError(401, "unauthorized", "Not authenticated")
    return ctx.user


def require_operator(ctx: TmContext) -> User:
    user = require_user(ctx)
    if not (user.roles & {ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE}):
        raise TwinError(403, "forbidden", "Operator role required")
    return user


def require_admin(ctx: TmContext) -> User:
    user = require_user(ctx)
    if ROLE_ADMIN not in user.roles:
        raise TwinError(403, "forbidden", "Admin role required")
    return user


def body_dict(ctx: TmContext) -> dict[str, Any]:
    body = ctx.body
    if body is None:
        return {}
    if not isinstance(body, dict):
        raise TwinError(422, "invalid_body", "JSON object required")
    return body


def query_str(ctx: TmContext, key: str, default: str | None = None) -> str | None:
    raw = ctx.query.get(key)
    if raw is None or raw == "":
        return default
    return raw


def query_int(
    ctx: TmContext,
    key: str,
    default: int,
    *,
    ge: int | None = None,
    le: int | None = None,
) -> int:
    raw = ctx.query.get(key)
    if raw is None or raw == "":
        value = default
    else:
        try:
            value = int(raw)
        except ValueError as exc:
            raise TwinError(422, "invalid_query", f"Invalid integer for {key}") from exc
    if ge is not None and value < ge:
        raise TwinError(422, "invalid_query", f"{key} must be >= {ge}")
    if le is not None and value > le:
        raise TwinError(422, "invalid_query", f"{key} must be <= {le}")
    return value


def query_opt_int(
    ctx: TmContext,
    key: str,
    *,
    ge: int | None = None,
    le: int | None = None,
) -> int | None:
    raw = ctx.query.get(key)
    if raw is None or raw == "":
        return None
    try:
        value = int(raw)
    except ValueError as exc:
        raise TwinError(422, "invalid_query", f"Invalid integer for {key}") from exc
    if ge is not None and value < ge:
        raise TwinError(422, "invalid_query", f"{key} must be >= {ge}")
    if le is not None and value > le:
        raise TwinError(422, "invalid_query", f"{key} must be <= {le}")
    return value
