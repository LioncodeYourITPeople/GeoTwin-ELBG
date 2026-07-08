"""Data sharing request, grant, and audit models."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "007_data_sharing"
down_revision: Union[str, None] = "006_proposals"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "data_share_requests",
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("dataset_id", sa.String(length=128), nullable=False),
        sa.Column("provider_pilot", sa.String(length=32), nullable=False),
        sa.Column("consumer_pilot", sa.String(length=32), nullable=False),
        sa.Column("requested_by", sa.String(length=128), nullable=False),
        sa.Column("requested_by_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("purpose", sa.String(length=128), nullable=False, server_default="cross-border-research"),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("policy_id", sa.String(length=64), nullable=False),
        sa.Column(
            "odrl_offer",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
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
        sa.PrimaryKeyConstraint("request_id"),
    )
    op.create_index("ix_data_share_requests_dataset_id", "data_share_requests", ["dataset_id"])
    op.create_index("ix_data_share_requests_provider_pilot", "data_share_requests", ["provider_pilot"])
    op.create_index("ix_data_share_requests_consumer_pilot", "data_share_requests", ["consumer_pilot"])
    op.create_index("ix_data_share_requests_requested_by", "data_share_requests", ["requested_by"])
    op.create_index("ix_data_share_requests_status", "data_share_requests", ["status"])
    op.create_index("ix_data_share_requests_created_at", "data_share_requests", ["created_at"])

    op.create_table(
        "data_share_grants",
        sa.Column("grant_id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("dataset_id", sa.String(length=128), nullable=False),
        sa.Column("provider_pilot", sa.String(length=32), nullable=False),
        sa.Column("consumer_pilot", sa.String(length=32), nullable=False),
        sa.Column(
            "granted_to_roles",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("granted_to_sub", sa.String(length=128), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["data_share_requests.request_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("grant_id"),
    )
    op.create_index("ix_data_share_grants_request_id", "data_share_grants", ["request_id"])
    op.create_index("ix_data_share_grants_dataset_id", "data_share_grants", ["dataset_id"])
    op.create_index("ix_data_share_grants_provider_pilot", "data_share_grants", ["provider_pilot"])
    op.create_index("ix_data_share_grants_consumer_pilot", "data_share_grants", ["consumer_pilot"])
    op.create_index("ix_data_share_grants_granted_to_sub", "data_share_grants", ["granted_to_sub"])
    op.create_index("ix_data_share_grants_expires_at", "data_share_grants", ["expires_at"])
    op.create_index("ix_data_share_grants_created_at", "data_share_grants", ["created_at"])

    op.create_table(
        "data_share_audit_events",
        sa.Column("event_id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=True),
        sa.Column("grant_id", sa.String(length=36), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["data_share_requests.request_id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index("ix_data_share_audit_events_request_id", "data_share_audit_events", ["request_id"])
    op.create_index("ix_data_share_audit_events_grant_id", "data_share_audit_events", ["grant_id"])
    op.create_index("ix_data_share_audit_events_event_type", "data_share_audit_events", ["event_type"])
    op.create_index("ix_data_share_audit_events_created_at", "data_share_audit_events", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_data_share_audit_events_created_at", table_name="data_share_audit_events")
    op.drop_index("ix_data_share_audit_events_event_type", table_name="data_share_audit_events")
    op.drop_index("ix_data_share_audit_events_grant_id", table_name="data_share_audit_events")
    op.drop_index("ix_data_share_audit_events_request_id", table_name="data_share_audit_events")
    op.drop_table("data_share_audit_events")

    op.drop_index("ix_data_share_grants_created_at", table_name="data_share_grants")
    op.drop_index("ix_data_share_grants_expires_at", table_name="data_share_grants")
    op.drop_index("ix_data_share_grants_granted_to_sub", table_name="data_share_grants")
    op.drop_index("ix_data_share_grants_consumer_pilot", table_name="data_share_grants")
    op.drop_index("ix_data_share_grants_provider_pilot", table_name="data_share_grants")
    op.drop_index("ix_data_share_grants_dataset_id", table_name="data_share_grants")
    op.drop_index("ix_data_share_grants_request_id", table_name="data_share_grants")
    op.drop_table("data_share_grants")

    op.drop_index("ix_data_share_requests_created_at", table_name="data_share_requests")
    op.drop_index("ix_data_share_requests_status", table_name="data_share_requests")
    op.drop_index("ix_data_share_requests_requested_by", table_name="data_share_requests")
    op.drop_index("ix_data_share_requests_consumer_pilot", table_name="data_share_requests")
    op.drop_index("ix_data_share_requests_provider_pilot", table_name="data_share_requests")
    op.drop_index("ix_data_share_requests_dataset_id", table_name="data_share_requests")
    op.drop_table("data_share_requests")
