"""Data sharing request, grant, and audit models."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class DataShareRequest(Base):
    """Cross-pilot dataset access request awaiting provider approval."""

    __tablename__ = "data_share_requests"

    request_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(128), index=True)
    provider_pilot: Mapped[str] = mapped_column(String(32), index=True)
    consumer_pilot: Mapped[str] = mapped_column(String(32), index=True)
    requested_by: Mapped[str] = mapped_column(String(128), index=True)
    requested_by_name: Mapped[str] = mapped_column(String(255), default="")
    purpose: Mapped[str] = mapped_column(String(128), default="cross-border-research")
    status: Mapped[str] = mapped_column(String(32), index=True)
    policy_id: Mapped[str] = mapped_column(String(64))
    odrl_offer: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    decided_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decided_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )


class DataShareGrant(Base):
    """Active cross-pilot dataset access entitlement."""

    __tablename__ = "data_share_grants"

    grant_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("data_share_requests.request_id", ondelete="CASCADE"),
        index=True,
    )
    dataset_id: Mapped[str] = mapped_column(String(128), index=True)
    provider_pilot: Mapped[str] = mapped_column(String(32), index=True)
    consumer_pilot: Mapped[str] = mapped_column(String(32), index=True)
    granted_to_roles: Mapped[list[str]] = mapped_column(JSONB, default=list)
    granted_to_sub: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    edc_agreement_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    edc_asset_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )


class DataShareAuditEvent(Base):
    """Append-only audit trail for data sharing lifecycle."""

    __tablename__ = "data_share_audit_events"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("data_share_requests.request_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    grant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    actor_sub: Mapped[str | None] = mapped_column(String(128), nullable=True)
    actor_sub_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    actor_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )
