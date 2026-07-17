"""Add pilot_case column to user_notifications for cross-border alert scoping."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "009_federation_notifications"
down_revision: Union[str, None] = "008_compliance_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "user_notifications",
        sa.Column("pilot_case", sa.String(length=32), nullable=True),
    )
    op.create_index(
        "ix_user_notifications_pilot_case",
        "user_notifications",
        ["pilot_case"],
    )


def downgrade() -> None:
    op.drop_index("ix_user_notifications_pilot_case", table_name="user_notifications")
    op.drop_column("user_notifications", "pilot_case")
