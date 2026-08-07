"""HTTP access audit middleware — persists pseudonymized events to Postgres."""

from __future__ import annotations

import logging
import re
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from auth.exceptions import AuthenticationError
from auth.pilot_scope import audit_pilot_scope
from auth.verifier import get_verifier
from db.gdpr import pseudonymize_ip, pseudonymize_sub
from db.models.security_audit import SecurityAuditEvent
from db.session import AsyncSessionLocal

logger = logging.getLogger("geotwin.access_audit")

_EXCLUDED_PREFIXES = (
    "/health",
    "/api/twin",
    "/api/auth/login",
    "/api/auth/refresh",
    "/api/tm/auth/login",
    "/api/tm/auth/refresh",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/static",
    "/favicon",
)

_RESOURCE_ID_PATTERNS = (
    re.compile(r"/api/proposals/(?P<id>[0-9a-f-]{36})"),
    re.compile(r"/api/sharing/requests/(?P<id>[0-9a-f-]{36})"),
    re.compile(r"/api/ml/scenarios/runs/(?P<id>[^/]+)"),
)


def _extract_resource_id(path: str) -> str | None:
    for pattern in _RESOURCE_ID_PATTERNS:
        match = pattern.search(path)
        if match:
            return match.group("id")
    return None


async def _persist_event(
    *,
    method: str,
    path: str,
    status_code: int,
    duration_ms: float,
    actor_sub_hash: str | None,
    pilot_scope: str | None,
    client_ip_hash: str,
    resource_id: str | None,
) -> None:
    try:
        async with AsyncSessionLocal() as session:
            session.add(
                SecurityAuditEvent(
                    event_id=str(uuid.uuid4()),
                    method=method,
                    path=path,
                    status_code=status_code,
                    duration_ms=duration_ms,
                    actor_sub_hash=actor_sub_hash,
                    pilot_scope=pilot_scope,
                    client_ip_hash=client_ip_hash,
                    resource_id=resource_id,
                    extra={},
                ),
            )
            await session.commit()
    except Exception:
        logger.exception("Failed to persist security audit event for %s %s", method, path)


class AccessAuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        path = request.url.path
        if any(path.startswith(prefix) for prefix in _EXCLUDED_PREFIXES):
            return await call_next(request)

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        actor_sub_hash: str | None = None
        pilot_scope: str | None = None
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header.split(" ", 1)[1].strip()
            try:
                user = get_verifier().authenticate(token)
                actor_sub_hash = pseudonymize_sub(user.sub)
                pilot_scope = audit_pilot_scope(user)
            except AuthenticationError:
                pass

        client_ip = request.client.host if request.client else "-"
        client_ip_hash = pseudonymize_ip(client_ip)

        await _persist_event(
            method=request.method,
            path=path,
            status_code=response.status_code,
            duration_ms=duration_ms,
            actor_sub_hash=actor_sub_hash,
            pilot_scope=pilot_scope,
            client_ip_hash=client_ip_hash,
            resource_id=_extract_resource_id(path),
        )

        return response
