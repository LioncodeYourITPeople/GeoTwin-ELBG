# db

Central package for database configuration, ORM models, migrations, and data-layer definitions.

Located at `storage/db/`; import as `db` (with `storage/` on `PYTHONPATH`).

## Layout

| Path | Purpose |
|------|---------|
| `config.py` | `DATABASE_URL` and related settings |
| `base.py` | SQLAlchemy declarative `Base` |
| `session.py` | Async engine, session factory, `ping_database()` |
| `fastapi.py` | `AsyncSessionDep` for route dependencies |
| `models/` | SQLAlchemy ORM models (import new models in `models/__init__.py`) |
| `schemas/` | Pydantic DTOs for records and data operations (not HTTP response shapes) |
| `alembic/` | Alembic migration scripts |

The REST API imports sessions from here instead of defining its own database layer:

```python
from app.dependencies.database import AsyncSessionDep
```

## Commands

```bash
make postgres.up          # start TimescaleDB + PostGIS (`make postgres.build` after Dockerfile changes)
make postgres.extensions  # idempotent extension bootstrap (stale volumes)
make db.check             # verify connectivity
make migrate              # apply migrations
make migrate.revision MSG="add example table"   # autogenerate revision
```

Environment variables are read from `.env` (`DATABASE_URL`, optional `DATABASE_ECHO`).
