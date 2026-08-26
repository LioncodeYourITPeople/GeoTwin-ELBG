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


def _normalise_dsn(url: str) -> str:
    for driver in ("+asyncpg", "+psycopg", "+psycopg2", "+aiopg"):
        if url.startswith(f"postgresql{driver}://"):
            return url.replace(f"postgresql{driver}://", "postgresql://", 1)
    return url


def _apply_procrastinate_schema() -> None:
    """Apply Procrastinate DDL via psycopg (multi-statement safe).

    Alembic uses asyncpg, which rejects multi-command prepared statements, so we
    cannot pass Procrastinate's bundled schema SQL through ``op.execute()``.
    """
    import os

    import procrastinate
    from db.config import get_database_settings
    from procrastinate.schema import SchemaManager

    raw = os.getenv("JOBS_DATABASE_URL") or os.getenv("DATABASE_URL") or get_database_settings().database_url
    connector = procrastinate.SyncPsycopgConnector(conninfo=_normalise_dsn(raw))
    try:
        connector.open()
        SchemaManager(connector).apply_schema()
    finally:
        connector.close()


def upgrade() -> None:
    _apply_procrastinate_schema()


def downgrade() -> None:
    statements = (
        "DROP TABLE IF EXISTS procrastinate_job_events CASCADE",
        "DROP TABLE IF EXISTS procrastinate_jobs CASCADE",
        "DROP TABLE IF EXISTS procrastinate_periodic_defers CASCADE",
        "DROP TYPE IF EXISTS procrastinate_job_event_type CASCADE",
        "DROP TYPE IF EXISTS procrastinate_job_status CASCADE",
        "DROP TYPE IF EXISTS procrastinate_job_to_defer_v1 CASCADE",
    )
    for statement in statements:
        op.execute(statement)
