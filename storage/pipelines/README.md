# pipelines (under storage/)

Bonobo ETL graphs for external data ingestion (CAMS, future openEO/Sentinel).

Located at `storage/pipelines/`; import as `pipelines` (with `storage/` on `PYTHONPATH`).

## Layout

| Path | Purpose |
| --- | --- |
| `config.py` | `PIPELINES_DRY_RUN`, sidecar prefix |
| `async_bridge.py` | Sync wrappers around async broker/files/db services |
| `nodes/` | Extract, transform, load callables |
| `graphs/` | Bonobo graph definitions |
| `run.py` | CLI: `python -m pipelines.run <graph>` |

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `PIPELINES_DRY_RUN` | `false` | Skip Scorpio, TimescaleDB, and Garage writes |
| `PIPELINES_CAMS_SIDECAR_PREFIX` | `pipelines/cams` | Garage key prefix for JSON sidecars |

Requires the same env as broker, db, and files modules (`SCORPIO_*`, `DATABASE_URL`, `GARAGE_*`).

## Graphs

| Graph | Description |
| --- | --- |
| `cams_demo` | Mock CAMS readings → `AirQualityObserved` → Scorpio + TimescaleDB + Garage |
| `sentinel_openeo` | Stub — prints not-implemented message |

## Usage

```bash
make infra.up migrate
make pipelines.demo
make pipelines.sentinel
```

Or directly:

```bash
PYTHONPATH=.:storage python -m pipelines.run cams_demo
```

## Operational model

Pipelines run as **ephemeral Python CLI jobs** (local dev or future Kubernetes CronJobs). No separate ETL service is required.

## Notes

- Bonobo 0.6.x needs `setuptools<81` (for `pkg_resources`, used by its `fs` dependency).
- `pipelines/_compat.py` restores legacy `collections` aliases required by Bonobo on Python 3.10+.
