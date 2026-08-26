"""Create a Procrastinate ``App`` with optional blueprints and import paths."""

from __future__ import annotations

from typing import Any, Sequence

import procrastinate


def create_app(
    *,
    blueprints: Sequence[procrastinate.Blueprint] = (),
    import_paths: Sequence[str] = (),
    connector: Any | None = None,
) -> procrastinate.App:
    """Build a :class:`procrastinate.App` ready for deferral.

    Parameters
    ----------
    blueprints:
        Pre-registered :class:`procrastinate.Blueprint` instances whose tasks
        should be available to the app.
    import_paths:
        Python dotted paths to modules that register tasks via
        ``@blueprint.task`` decorators.  Procrastinate will import them at
        worker start-up so the tasks are discoverable.
    connector:
        Override the database connector (useful for testing).  When *None* the
        default Psycopg connector is created from the DSN returned by
        :func:`jobs.config.get_jobs_dsn`.
    """
    if connector is None:
        from jobs.config import get_jobs_dsn

        connector = procrastinate.PsycopgConnector(conn_info=get_jobs_dsn())

    app = procrastinate.App(connector=connector)

    for bp in blueprints:
        app.register_blueprint(bp)

    for path in import_paths:
        app.add_import_paths(path)

    return app
