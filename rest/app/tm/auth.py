"""Public Twin Manager login / refresh."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from adapter import TmContext, TwinError

from app.routers.auth import twin_manager_login, twin_manager_refresh
from app.schemas.auth import TwinLoginRequest, TwinRefreshRequest


class Auth:
    async def login(self, ctx: TmContext) -> Any:
        try:
            body = TwinLoginRequest.model_validate(ctx.body or {})
        except ValidationError as exc:
            raise TwinError(422, "invalid_body", "Invalid login request") from exc
        return twin_manager_login(body)

    async def refresh(self, ctx: TmContext) -> Any:
        try:
            body = TwinRefreshRequest.model_validate(ctx.body or {})
        except ValidationError as exc:
            raise TwinError(422, "invalid_body", "Invalid refresh request") from exc
        return twin_manager_refresh(body)
