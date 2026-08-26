"""Apply the Procrastinate schema to the target database."""

from __future__ import annotations

import procrastinate


def apply_schema(app: procrastinate.App | None = None) -> None:
    """Create Procrastinate's tables (``procrastinate_*``) if they do not exist.

    This is a synchronous call suitable for Alembic migrations and CLI usage.
    When *app* is provided the schema is applied via its connector; otherwise
    only the SQL is returned (useful for ``op.execute()`` in Alembic).
    """
    sql = procrastinate.schema.SchemaManager.get_schema()
    if app is not None:
        with app.open():
            app.connector.execute_query(sql)
    return sql
