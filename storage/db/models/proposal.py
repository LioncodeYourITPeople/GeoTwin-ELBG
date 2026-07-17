"""Human oversight proposal workflow models."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Proposal(Base):
    """AI-generated suggestion awaiting human review."""

    __tablename__ = "proposals"

    proposal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_type: Mapped[str] = mapped_column(String(32), index=True)
    source_id: Mapped[str] = mapped_column(String(128), index=True)
    pilot_case: Mapped[str] = mapped_column(String(32), index=True)
    title: Mapped[str] = mapped_column(String(512))
    summary: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), index=True)
    source_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    adapted_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    transparency: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    assigned_to: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    created_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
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


class ProposalComment(Base):
    """Comment on a proposal during review."""

    __tablename__ = "proposal_comments"

    comment_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("proposals.proposal_id", ondelete="CASCADE"),
        index=True,
    )
    author_sub: Mapped[str] = mapped_column(String(128), index=True)
    author_name: Mapped[str] = mapped_column(String(255), default="")
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )


class ProposalAuditEvent(Base):
    """Append-only audit trail for proposal lifecycle events."""

    __tablename__ = "proposal_audit_events"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("proposals.proposal_id", ondelete="CASCADE"),
        index=True,
    )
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


class UserNotification(Base):
    """In-app notification for proposal workflow events."""

    __tablename__ = "user_notifications"

    notification_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    recipient_sub: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    recipient_role: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    pilot_case: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    proposal_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("proposals.proposal_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    notification_type: Mapped[str] = mapped_column(String(32), index=True)
    title: Mapped[str] = mapped_column(String(512))
    body: Mapped[str] = mapped_column(Text, default="")
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )
