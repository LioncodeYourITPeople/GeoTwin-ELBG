"""Add pm10 and o3 to scorpio_locations."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "012_scorpio_pm10_o3"
down_revision = "011_procrastinate_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("scorpio_locations", sa.Column("pm10", sa.Float(), nullable=True))
    op.add_column("scorpio_locations", sa.Column("o3", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("scorpio_locations", "o3")
    op.drop_column("scorpio_locations", "pm10")