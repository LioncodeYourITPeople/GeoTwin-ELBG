"""Apply Procrastinate schema for Postgres-backed job queue.

Revision ID: 011_procrastinate_schema
Revises: 010_ngsi_obs_entity_unique
"""

from typing import Sequence, Union

from alembic import op

# alembic_version.version_num is VARCHAR(32) — keep revision ids <= 32 chars.
revision: str = "011_procrastinate_schema"
down_revision: Union[str, None] = "010_ngsi_obs_entity_unique"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _get_schema_sql() -> str:
    """Return the Procrastinate schema SQL (read from package data)."""
    from procrastinate.schema import SchemaManager

    return str(SchemaManager.get_schema())


def upgrade() -> None:
    op.execute(_get_schema_sql())


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS procrastinate_job_events CASCADE;
        DROP TABLE IF EXISTS procrastinate_jobs CASCADE;
        DROP TABLE IF EXISTS procrastinate_periodic_defers CASCADE;
        DROP TYPE IF EXISTS procrastinate_job_event_type CASCADE;
        DROP TYPE IF EXISTS procrastinate_job_status CASCADE;
        DROP TYPE IF EXISTS procrastinate_job_to_defer_v1 CASCADE;
        """
    )
