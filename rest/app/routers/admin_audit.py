"""Admin access audit query endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from auth.models import User
from db.models.security_audit import SecurityAuditEvent

from app.dependencies.database import AsyncSessionDep
from app.dependencies.roles import RequireAdmin

router = APIRouter(prefix="/admin/audit", tags=["admin-audit"])


class SecurityAuditEventItem(BaseModel):
    event_id: str
    method: str
    path: str
    status_code: int
    duration_ms: float
    actor_sub_hash: str | None = None
    pilot_scope: str | None = None
    client_ip_hash: str | None = None
    resource_id: str | None = None
    created_at: datetime


class SecurityAuditListResponse(BaseModel):
    total: int
    items: list[SecurityAuditEventItem] = Field(default_factory=list)


@router.get("/access", response_model=SecurityAuditListResponse)
async def list_access_audit(
    _admin: Annotated[User, Depends(RequireAdmin)],
    session: AsyncSessionDep,
    actor_sub_hash: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> SecurityAuditListResponse:
    query = select(SecurityAuditEvent)
    count_query = select(func.count()).select_from(SecurityAuditEvent)

    if actor_sub_hash:
        query = query.where(SecurityAuditEvent.actor_sub_hash == actor_sub_hash)
        count_query = count_query.where(SecurityAuditEvent.actor_sub_hash == actor_sub_hash)
    if since:
        query = query.where(SecurityAuditEvent.created_at >= since)
        count_query = count_query.where(SecurityAuditEvent.created_at >= since)
    if until:
        query = query.where(SecurityAuditEvent.created_at <= until)
        count_query = count_query.where(SecurityAuditEvent.created_at <= until)

    total = (await session.execute(count_query)).scalar_one()
    rows = (
        await session.execute(
            query.order_by(SecurityAuditEvent.created_at.desc()).limit(limit).offset(offset),
        )
    ).scalars().all()

    return SecurityAuditListResponse(
        total=total,
        items=[
            SecurityAuditEventItem(
                event_id=row.event_id,
                method=row.method,
                path=row.path,
                status_code=row.status_code,
                duration_ms=row.duration_ms,
                actor_sub_hash=row.actor_sub_hash,
                pilot_scope=row.pilot_scope,
                client_ip_hash=row.client_ip_hash,
                resource_id=row.resource_id,
                created_at=row.created_at,
            )
            for row in rows
        ],
    )
