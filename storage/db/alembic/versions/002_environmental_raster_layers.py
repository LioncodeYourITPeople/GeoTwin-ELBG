"""Environmental raster layer catalog and PostGIS raster storage."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry, Raster
from sqlalchemy.dialects import postgresql

revision: str = "002_environmental_raster_layers"
down_revision: Union[str, None] = "001_ngsi_observation_history"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis_raster")

    op.create_table(
        "environmental_raster_layers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("indicator", sa.String(length=32), nullable=False),
        sa.Column("pilot_region", sa.String(length=64), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("composite_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("composite_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("storage_key", sa.String(length=1024), nullable=False),
        sa.Column("public_url", sa.String(length=2048), nullable=True),
        sa.Column("crs", sa.String(length=64), nullable=False),
        sa.Column("bbox", Geometry(geometry_type="POLYGON", srid=4326), nullable=False),
        sa.Column("stats", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_job_id", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_environmental_raster_layers_indicator",
        "environmental_raster_layers",
        ["indicator"],
    )
    op.create_index(
        "ix_environmental_raster_layers_pilot_region",
        "environmental_raster_layers",
        ["pilot_region"],
    )
    op.create_index(
        "ix_environmental_raster_layers_observed_at",
        "environmental_raster_layers",
        ["observed_at"],
    )

    op.create_table(
        "environmental_raster_tiles",
        sa.Column("rid", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("layer_id", sa.Integer(), nullable=False),
        sa.Column("rast", Raster(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["layer_id"], ["environmental_raster_layers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("rid"),
    )
    op.create_index(
        "ix_environmental_raster_tiles_layer_id",
        "environmental_raster_tiles",
        ["layer_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_environmental_raster_tiles_layer_id", table_name="environmental_raster_tiles")
    op.drop_table("environmental_raster_tiles")
    op.drop_index("ix_environmental_raster_layers_observed_at", table_name="environmental_raster_layers")
    op.drop_index("ix_environmental_raster_layers_pilot_region", table_name="environmental_raster_layers")
    op.drop_index("ix_environmental_raster_layers_indicator", table_name="environmental_raster_layers")
    op.drop_table("environmental_raster_layers")
