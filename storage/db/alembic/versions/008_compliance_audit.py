"""Compliance and security audit migrations."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "008_compliance_audit"
down_revision: Union[str, None] = "007_data_sharing"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "security_audit_events",
        sa.Column("event_id", sa.String(length=36), nullable=False),
        sa.Column("method", sa.String(length=16), nullable=False),
        sa.Column("path", sa.String(length=512), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("actor_sub_hash", sa.String(length=64), nullable=True),
        sa.Column("pilot_scope", sa.String(length=32), nullable=True),
        sa.Column("client_ip_hash", sa.String(length=64), nullable=True),
        sa.Column("resource_id", sa.String(length=128), nullable=True),
        sa.Column(
            "extra",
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
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index("ix_security_audit_events_method", "security_audit_events", ["method"])
    op.create_index("ix_security_audit_events_path", "security_audit_events", ["path"])
    op.create_index("ix_security_audit_events_status_code", "security_audit_events", ["status_code"])
    op.create_index(
        "ix_security_audit_events_actor_sub_hash",
        "security_audit_events",
        ["actor_sub_hash"],
    )
    op.create_index("ix_security_audit_events_pilot_scope", "security_audit_events", ["pilot_scope"])
    op.create_index("ix_security_audit_events_resource_id", "security_audit_events", ["resource_id"])
    op.create_index("ix_security_audit_events_created_at", "security_audit_events", ["created_at"])

    op.add_column(
        "proposal_audit_events",
        sa.Column("actor_sub_hash", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_proposal_audit_events_actor_sub_hash",
        "proposal_audit_events",
        ["actor_sub_hash"],
    )

    op.add_column(
        "data_share_audit_events",
        sa.Column("actor_sub_hash", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_data_share_audit_events_actor_sub_hash",
        "data_share_audit_events",
        ["actor_sub_hash"],
    )

    op.create_table(
        "privacy_erasure_requests",
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("user_sub", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("decided_by", sa.String(length=128), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("request_id"),
    )
    op.create_index("ix_privacy_erasure_requests_user_sub", "privacy_erasure_requests", ["user_sub"])
    op.create_index("ix_privacy_erasure_requests_status", "privacy_erasure_requests", ["status"])
    op.create_index("ix_privacy_erasure_requests_created_at", "privacy_erasure_requests", ["created_at"])


def downgrade() -> None:
    op.drop_table("privacy_erasure_requests")
    op.drop_index("ix_data_share_audit_events_actor_sub_hash", table_name="data_share_audit_events")
    op.drop_column("data_share_audit_events", "actor_sub_hash")
    op.drop_index("ix_proposal_audit_events_actor_sub_hash", table_name="proposal_audit_events")
    op.drop_column("proposal_audit_events", "actor_sub_hash")
    op.drop_table("security_audit_events")
