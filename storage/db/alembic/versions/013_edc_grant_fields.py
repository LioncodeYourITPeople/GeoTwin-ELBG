"""Add EDC agreement metadata to data share grants."""

from alembic import op
import sqlalchemy as sa

revision = "013_edc_grant_fields"
down_revision = "012_scorpio_pm10_o3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "data_share_grants",
        sa.Column("edc_agreement_id", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "data_share_grants",
        sa.Column("edc_asset_id", sa.String(length=128), nullable=True),
    )
    op.create_index(
        "ix_data_share_grants_edc_agreement_id",
        "data_share_grants",
        ["edc_agreement_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_data_share_grants_edc_agreement_id", table_name="data_share_grants")
    op.drop_column("data_share_grants", "edc_asset_id")
    op.drop_column("data_share_grants", "edc_agreement_id")