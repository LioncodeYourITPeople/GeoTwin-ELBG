"""NGSI-LD observation history table with Timescale hypertable."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001_ngsi_observation_history"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ngsi_observation_history",
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("entity_id", sa.String(length=512), nullable=False),
        sa.Column("entity_type", sa.String(length=128), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("observed_at", "id"),
    )
    op.create_index(
        "ix_ngsi_observation_history_entity_id",
        "ngsi_observation_history",
        ["entity_id"],
    )
    op.create_index(
        "ix_ngsi_observation_history_entity_type",
        "ngsi_observation_history",
        ["entity_type"],
    )
    op.create_index(
        "ix_ngsi_observation_history_created_at",
        "ngsi_observation_history",
        ["created_at"],
    )

    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
    op.execute(
        "SELECT create_hypertable('ngsi_observation_history'::regclass, "
        "'observed_at', if_not_exists => TRUE);",
    )


def downgrade() -> None:
    op.drop_index("ix_ngsi_observation_history_created_at", table_name="ngsi_observation_history")
    op.drop_index("ix_ngsi_observation_history_entity_type", table_name="ngsi_observation_history")
    op.drop_index("ix_ngsi_observation_history_entity_id", table_name="ngsi_observation_history")
    op.drop_table("ngsi_observation_history")
