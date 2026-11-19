"""Apply the Procrastinate schema to the target database."""

from __future__ import annotations

import procrastinate
from procrastinate.schema import SchemaManager


_INSTALLED_QUERY = """
SELECT EXISTS (
    SELECT 1
    FROM information_schema.tables
    WHERE table_schema = 'public'
      AND table_name = 'procrastinate_jobs'
) AS installed
"""


def procrastinate_schema_installed(app: procrastinate.App) -> bool:
    """Return whether core Procrastinate tables are already present."""
    with app.open():
        sync = app.connector.get_sync_connector()
        row = sync.execute_query_one(query=_INSTALLED_QUERY)
    if isinstance(row, dict):
        return bool(row.get("installed"))
    return bool(row[0]) if row else False


def apply_schema(app: procrastinate.App | None = None) -> tuple[str, bool]:
    """Create Procrastinate's tables (``procrastinate_*``) if they do not exist.

    Uses Procrastinate's connector so multi-statement schema SQL is applied
    safely (unlike a single ``op.execute()`` under asyncpg).

    Returns ``(schema_sql, applied)`` where *applied* is ``False`` when the
    schema was already present (e.g. from ``alembic`` revision
    ``011_procrastinate_schema``).
    """
    sql = SchemaManager.get_schema()
    if app is None:
        return sql, False
    if procrastinate_schema_installed(app):
        return sql, False
    with app.open():
        SchemaManager(app.connector).apply_schema()
    return sql, True
