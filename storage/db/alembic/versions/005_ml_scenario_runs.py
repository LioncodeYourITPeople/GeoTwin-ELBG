"""ML scenario run tracking table."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "005_ml_scenario_runs"
down_revision: Union[str, None] = "004_ml_inference_runs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ml_scenario_runs",
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("scenario_name", sa.String(length=255), nullable=False),
        sa.Column(
            "scenario_definition",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "impacts",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "baseline_metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "scenario_metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "model_versions",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "errors",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index(
        "ix_ml_scenario_runs_scenario_name",
        "ml_scenario_runs",
        ["scenario_name"],
    )
    op.create_index(
        "ix_ml_scenario_runs_started_at",
        "ml_scenario_runs",
        ["started_at"],
    )
    op.create_index(
        "ix_ml_scenario_runs_created_at",
        "ml_scenario_runs",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_ml_scenario_runs_created_at", table_name="ml_scenario_runs")
    op.drop_index("ix_ml_scenario_runs_started_at", table_name="ml_scenario_runs")
    op.drop_index("ix_ml_scenario_runs_scenario_name", table_name="ml_scenario_runs")
    op.drop_table("ml_scenario_runs")
