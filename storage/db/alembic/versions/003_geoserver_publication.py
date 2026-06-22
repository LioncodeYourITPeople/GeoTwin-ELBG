"""GeoServer publication tables, Scorpio materialized locations, and read-only role."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry, Raster
from sqlalchemy.dialects import postgresql

revision: str = "003_geoserver_publication"
down_revision: Union[str, None] = "002_environmental_raster_layers"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GEOSERVER_RO_PASSWORD = "geoserver_ro"


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'geoserver_ro') THEN
                CREATE ROLE geoserver_ro LOGIN PASSWORD '{GEOSERVER_RO_PASSWORD}';
            END IF;
        END
        $$;
        """
    )
    op.execute("GRANT CONNECT ON DATABASE geotwin TO geoserver_ro")
    op.execute("GRANT USAGE ON SCHEMA public TO geoserver_ro")

    op.create_table(
        "reference_osm_roads",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("pilot_region", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False, server_default="osm"),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("geom", Geometry(geometry_type="MULTILINESTRING", srid=4326), nullable=False),
        sa.Column("properties", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "source_id", name="uq_reference_osm_roads_source"),
    )
    op.create_index("ix_reference_osm_roads_pilot_region", "reference_osm_roads", ["pilot_region"])
    op.execute(
        "CREATE INDEX ix_reference_osm_roads_geom ON reference_osm_roads USING GIST (geom)",
    )

    op.create_table(
        "reference_landuse",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("pilot_region", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False, server_default="eea"),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("landuse_class", sa.String(length=128), nullable=True),
        sa.Column("geom", Geometry(geometry_type="MULTIPOLYGON", srid=4326), nullable=False),
        sa.Column("properties", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "source_id", name="uq_reference_landuse_source"),
    )
    op.create_index("ix_reference_landuse_pilot_region", "reference_landuse", ["pilot_region"])
    op.execute(
        "CREATE INDEX ix_reference_landuse_geom ON reference_landuse USING GIST (geom)",
    )

    op.create_table(
        "reference_admin_boundaries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("pilot_region", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False, server_default="inspire"),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("admin_level", sa.String(length=32), nullable=True),
        sa.Column("name", sa.String(length=256), nullable=True),
        sa.Column("geom", Geometry(geometry_type="MULTIPOLYGON", srid=4326), nullable=False),
        sa.Column("properties", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "source_id", name="uq_reference_admin_boundaries_source"),
    )
    op.create_index(
        "ix_reference_admin_boundaries_pilot_region",
        "reference_admin_boundaries",
        ["pilot_region"],
    )
    op.execute(
        "CREATE INDEX ix_reference_admin_boundaries_geom "
        "ON reference_admin_boundaries USING GIST (geom)",
    )

    op.create_table(
        "scorpio_locations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entity_id", sa.String(length=512), nullable=False),
        sa.Column("entity_type", sa.String(length=128), nullable=False),
        sa.Column("pilot_region", sa.String(length=64), nullable=True),
        sa.Column("vulnerability_score", sa.Float(), nullable=True),
        sa.Column("pm25", sa.Float(), nullable=True),
        sa.Column("no2", sa.Float(), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("geom", Geometry(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("properties", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entity_id", name="uq_scorpio_locations_entity_id"),
    )
    op.create_index("ix_scorpio_locations_entity_type", "scorpio_locations", ["entity_type"])
    op.create_index("ix_scorpio_locations_pilot_region", "scorpio_locations", ["pilot_region"])
    op.execute(
        "CREATE INDEX ix_scorpio_locations_geom ON scorpio_locations USING GIST (geom)",
    )

    op.execute(
        """
        CREATE OR REPLACE VIEW environmental_raster_publish AS
        SELECT
            l.id AS layer_id,
            l.indicator,
            l.pilot_region,
            l.observed_at,
            t.rid AS tile_rid,
            t.rast,
            l.bbox
        FROM environmental_raster_layers l
        JOIN environmental_raster_tiles t ON t.layer_id = l.id
        """
    )

    publication_tables = (
        "reference_osm_roads",
        "reference_landuse",
        "reference_admin_boundaries",
        "scorpio_locations",
        "environmental_raster_layers",
        "environmental_raster_tiles",
    )
    for table in publication_tables:
        op.execute(f"GRANT SELECT ON {table} TO geoserver_ro")
    op.execute("GRANT SELECT ON environmental_raster_publish TO geoserver_ro")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS environmental_raster_publish")
    op.drop_table("scorpio_locations")
    op.drop_table("reference_admin_boundaries")
    op.drop_table("reference_landuse")
    op.drop_table("reference_osm_roads")
    op.execute("REVOKE ALL ON SCHEMA public FROM geoserver_ro")
    op.execute("DROP ROLE IF EXISTS geoserver_ro")
