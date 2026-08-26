"""Procrastinate app wired with GeoTwin-specific blueprints.

The app is created lazily on first access so that import-time does not
require ``DATABASE_URL`` to be set (tests, CLI help, etc.).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import procrastinate

_app: procrastinate.App | None = None


def get_app() -> procrastinate.App:
    """Return the singleton Procrastinate app, creating it on first call."""
    global _app  # noqa: PLW0603
    if _app is None:
        from jobs.factory import create_app
        from tasks.scenarios import scenarios_bp

        _app = create_app(
            blueprints=[(scenarios_bp, "scenarios")],
            import_paths=["tasks.scenarios"],
        )
    return _app


# Backward-compatible attribute for ``from tasks.app import app``.
# Accessing this triggers lazy creation.
class _AppProxy:
    def __getattr__(self, name: str) -> object:
        return getattr(get_app(), name)


app = _AppProxy()
