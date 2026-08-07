"""Structured HTTP access logging middleware for GDPR audit trail."""

from __future__ import annotations

import logging
import time
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from db.gdpr import pseudonymize_ip, pseudonymize_sub

logger = logging.getLogger("geotwin.access_log")

_EXCLUDED_PATHS = frozenset(
    {
        "/health",
        "/api/twin",
        "/api/auth/login",
        "/api/auth/refresh",
        "/api/tm/auth/login",
        "/api/tm/auth/refresh",
        "/docs",
        "/openapi.json",
        "/redoc",
    }
)


def _extract_user_sub(request: Request) -> str | None:
    user = getattr(request.state, "user", None)
    if user is None:
        return None
    return getattr(user, "sub", None)


def _extract_pilot_scope(request: Request) -> str | None:
    user = getattr(request.state, "user", None)
    if user is None:
        return None
    claims = getattr(user, "claims", {})
    return claims.get("pilotCase")


class AccessLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        path = request.url.path
        if any(path.startswith(ex) for ex in _EXCLUDED_PATHS):
            return await call_next(request)

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        user_sub = _extract_user_sub(request)
        pilot_scope = _extract_pilot_scope(request)
        client_ip = request.client.host if request.client else "-"
        logged_sub = pseudonymize_sub(user_sub) if user_sub else "anonymous"
        logged_ip = pseudonymize_ip(client_ip)

        logger.info(
            "request",
            extra={
                "method": request.method,
                "path": path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "user_sub": logged_sub,
                "pilot_scope": pilot_scope or "-",
                "client_ip": logged_ip,
            },
        )

        if response.status_code >= 500:
            logger.warning(
                "server_error",
                extra={
                    "method": request.method,
                    "path": path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                    "user_sub": logged_sub,
                },
            )

        return response
