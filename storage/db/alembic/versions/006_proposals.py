"""Proposal workflow, audit trail, and in-app notifications."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "006_proposals"
down_revision: Union[str, None] = "005_ml_scenario_runs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "proposals",
        sa.Column("proposal_id", sa.String(length=36), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("pilot_case", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "source_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "adapted_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "transparency",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("assigned_to", sa.String(length=128), nullable=True),
        sa.Column("created_by", sa.String(length=128), nullable=True),
        sa.Column("decided_by", sa.String(length=128), nullable=True),
        sa.Column("decided_by_name", sa.String(length=255), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_rationale", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("proposal_id"),
        sa.UniqueConstraint("source_type", "source_id", name="uq_proposals_source"),
    )
    op.create_index("ix_proposals_source_type", "proposals", ["source_type"])
    op.create_index("ix_proposals_source_id", "proposals", ["source_id"])
    op.create_index("ix_proposals_pilot_case", "proposals", ["pilot_case"])
    op.create_index("ix_proposals_status", "proposals", ["status"])
    op.create_index("ix_proposals_assigned_to", "proposals", ["assigned_to"])
    op.create_index("ix_proposals_created_at", "proposals", ["created_at"])

    op.create_table(
        "proposal_comments",
        sa.Column("comment_id", sa.String(length=36), nullable=False),
        sa.Column("proposal_id", sa.String(length=36), nullable=False),
        sa.Column("author_sub", sa.String(length=128), nullable=False),
        sa.Column("author_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.proposal_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("comment_id"),
    )
    op.create_index("ix_proposal_comments_proposal_id", "proposal_comments", ["proposal_id"])
    op.create_index("ix_proposal_comments_author_sub", "proposal_comments", ["author_sub"])
    op.create_index("ix_proposal_comments_created_at", "proposal_comments", ["created_at"])

    op.create_table(
        "proposal_audit_events",
        sa.Column("event_id", sa.String(length=36), nullable=False),
        sa.Column("proposal_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("actor_sub", sa.String(length=128), nullable=True),
        sa.Column("actor_name", sa.String(length=255), nullable=True),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.proposal_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index(
        "ix_proposal_audit_events_proposal_id",
        "proposal_audit_events",
        ["proposal_id"],
    )
    op.create_index(
        "ix_proposal_audit_events_event_type",
        "proposal_audit_events",
        ["event_type"],
    )
    op.create_index(
        "ix_proposal_audit_events_created_at",
        "proposal_audit_events",
        ["created_at"],
    )

    op.create_table(
        "user_notifications",
        sa.Column("notification_id", sa.String(length=36), nullable=False),
        sa.Column("recipient_sub", sa.String(length=128), nullable=True),
        sa.Column("recipient_role", sa.String(length=64), nullable=True),
        sa.Column("proposal_id", sa.String(length=36), nullable=True),
        sa.Column("notification_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.proposal_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("notification_id"),
    )
    op.create_index(
        "ix_user_notifications_recipient_sub",
        "user_notifications",
        ["recipient_sub"],
    )
    op.create_index(
        "ix_user_notifications_recipient_role",
        "user_notifications",
        ["recipient_role"],
    )
    op.create_index(
        "ix_user_notifications_proposal_id",
        "user_notifications",
        ["proposal_id"],
    )
    op.create_index(
        "ix_user_notifications_notification_type",
        "user_notifications",
        ["notification_type"],
    )
    op.create_index(
        "ix_user_notifications_created_at",
        "user_notifications",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_user_notifications_created_at", table_name="user_notifications")
    op.drop_index("ix_user_notifications_notification_type", table_name="user_notifications")
    op.drop_index("ix_user_notifications_proposal_id", table_name="user_notifications")
    op.drop_index("ix_user_notifications_recipient_role", table_name="user_notifications")
    op.drop_index("ix_user_notifications_recipient_sub", table_name="user_notifications")
    op.drop_table("user_notifications")

    op.drop_index("ix_proposal_audit_events_created_at", table_name="proposal_audit_events")
    op.drop_index("ix_proposal_audit_events_event_type", table_name="proposal_audit_events")
    op.drop_index("ix_proposal_audit_events_proposal_id", table_name="proposal_audit_events")
    op.drop_table("proposal_audit_events")

    op.drop_index("ix_proposal_comments_created_at", table_name="proposal_comments")
    op.drop_index("ix_proposal_comments_author_sub", table_name="proposal_comments")
    op.drop_index("ix_proposal_comments_proposal_id", table_name="proposal_comments")
    op.drop_table("proposal_comments")

    op.drop_index("ix_proposals_created_at", table_name="proposals")
    op.drop_index("ix_proposals_assigned_to", table_name="proposals")
    op.drop_index("ix_proposals_status", table_name="proposals")
    op.drop_index("ix_proposals_pilot_case", table_name="proposals")
    op.drop_index("ix_proposals_source_id", table_name="proposals")
    op.drop_index("ix_proposals_source_type", table_name="proposals")
    op.drop_table("proposals")
