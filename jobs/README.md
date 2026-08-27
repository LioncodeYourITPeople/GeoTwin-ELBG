# jobs — portable Procrastinate job-queue kit

Zero-domain-imports package that wraps [Procrastinate](https://procrastinate.readthedocs.io/) for Postgres-backed async job deferral. Copy this directory as-is into any FastAPI twin repo (e.g. Aquaguard).

## Quick start (vendor)

```bash
# 1. Copy jobs/ into your twin repo root
cp -r /path/to/GeoTwin-ELBG/jobs ./jobs

# 2. Add dependencies
echo "-r jobs/requirements.txt" >> requirements.txt

# 3. Create your tasks/ package (see tasks/README or tasks/ in GeoTwin)
export JOBS_APP=tasks.app:app

# 4. Apply schema once
python -m jobs schema
# or via make migrate (Alembic revision calls jobs.schema.apply_schema)

# 5. Open connector in FastAPI lifespan
from jobs.fastapi import open_jobs
from jobs.factory import create_app

# 6. Start the worker host process
python -m jobs start          # background (pid/log under .geotwin/)
python -m jobs worker         # foreground
python -m jobs status         # JSON status
```

## Package layout

| File | Role |
|------|------|
| `config.py` | Read `JOBS_DATABASE_URL` or fall back to `DATABASE_URL` |
| `dsn.py` | Normalize `postgresql+asyncpg://…` → `postgresql://…` for Psycopg |
| `factory.py` | `create_app(*, blueprints=(), import_paths=(), connector=None) -> App` |
| `fastapi.py` | Async lifespan helper: `async with app.open_async(): yield` (defer only) |
| `schema.py` | `apply_schema(app)` wrapping Procrastinate schema apply for migrations/CLI |
| `__main__.py` | Thin CLI: `python -m jobs worker` / `start` / `stop` / `status` / `schema` |
| `requirements.txt` | `procrastinate` + `psycopg[binary]` |

## Hard rule

`jobs/` must **not** import `ml`, `rest`, `broker`, `db` models, or any twin domain code. Aquaguard copies this folder as-is.

## Transfer checklist

1. Copy `jobs/` into Aquaguard repo root.
2. Add `-r jobs/requirements.txt` to Aquaguard's install path.
3. Create Aquaguard `tasks/` with its blueprints; set `JOBS_APP=tasks.app:app`.
4. Apply schema once (`make migrate` or `python -m jobs schema`).
5. Open app in FastAPI lifespan; run `python -m jobs worker` as a host process.
6. Defer only serializable args; keep domain persistence in Aquaguard's own tables.
