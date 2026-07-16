"""Security audit event persistence for GDPR Art. 32 access logging."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class SecurityAuditEvent(Base):
    """Append-only HTTP access audit trail (pseudonymized actors)."""

    __tablename__ = "security_audit_events"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    method: Mapped[str] = mapped_column(String(16), index=True)
    path: Mapped[str] = mapped_column(String(512), index=True)
    status_code: Mapped[int] = mapped_column(Integer, index=True)
    duration_ms: Mapped[float] = mapped_column()
    actor_sub_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    pilot_scope: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    client_ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    extra: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )
