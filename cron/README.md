# GeoTwin ingestion scheduler

Local background scheduler for Bonobo ETL pipelines (`storage/pipelines/`). Runs ingestion jobs on cron expressions (UTC), equivalent to the schedules in `deploy/k8s/cronjobs/ingestion.yaml` but without Kubernetes.

## Prerequisites

- Python 3.11 or 3.12 with project dependencies installed (`make install`)
- Infrastructure up when pipelines need it: `make infra.up migrate`
- Repo `.env` configured (same variables as manual pipeline runs)

## Quick start

```bash
# From repo root (after source scripts/sourceme or make install)
make cron.start
make cron.status
make cron.list
make cron.stop
```

Or directly:

```bash
PYTHONPATH=.:storage python -m cron start
PYTHONPATH=.:storage python -m cron stop
```

`start` detaches into the background. Use `--foreground` to keep the process attached (useful for debugging):

```bash
PYTHONPATH=.:storage python -m cron start --foreground
```

## Commands

| Command | Description |
| --- | --- |
| `start` | Start the scheduler (background daemon by default) |
| `start --foreground` | Run in the foreground |
| `start --python PATH` | Override the Python interpreter for pipeline subprocesses |
| `stop` | Stop the background scheduler (SIGTERM, then SIGKILL if needed) |
| `status` | JSON status: running pid, log path, next run times |
| `list` | Human-readable schedule table |
| `run-now TARGET` | Run one pipeline immediately (`cams`, `cams_demo`, …) |

Makefile aliases: `make cron.start`, `cron.stop`, `cron.status`, `cron.list`, `make cron.run-now JOB=cams`.

## Scheduled jobs

All times are **UTC** (standard 5-field cron syntax).

| Job id | Graph | Schedule | Description |
| --- | --- | --- | --- |
| `cams` | `cams_demo` | `0 */6 * * *` | CAMS air-quality forecast |
| `eea` | `eea_stations` | `30 2 * * *` | EEA reference air-quality stations |
| `osm` | `osm_roads` | `0 3 * * 0` | OSM road network summary (Sundays) |
| `eurostat` | `eurostat_context` | `0 4 1 * *` | Eurostat demographic snapshot (1st of month) |
| `sentinel` | `sentinel_catalog` | `15 */12 * * *` | Sentinel STAC catalog metadata |
| `sentinel-indicators` | `sentinel_openeo` | `0 5 * * 1` | openEO NDVI / NO₂ / aerosol / LST composites (Mondays) |
| `reference-geodata` | `reference_geodata` | `0 3 * * 0` | Reference vector layers for GeoServer (OSM, EEA, INSPIRE) |
| `scorpio-sync` | `scorpio_to_postgis` | `30 2 * * *` | Sync Scorpio entity locations to PostGIS for WFS |

Schedules are defined in `cron/schedules.py` and mirrored in [`deploy/k8s/cronjobs/ingestion.yaml`](../deploy/k8s/cronjobs/ingestion.yaml).

## Runtime files

| Path | Purpose |
| --- | --- |
| `.geotwin/cron.pid` | Background process id |
| `.geotwin/cron.log` | Scheduler and pipeline stdout/stderr |

Both paths are gitignored. Remove them manually if the daemon exits uncleanly and `stop` reports a stale pid.

## Environment

| Variable | Default | Description |
| --- | --- | --- |
| `GEOTWIN_CRON_POLL_SECONDS` | `30` | How often the daemon checks for due jobs (minimum 5) |
| `GEOTWIN_CRON_TZ` | `UTC` | Documented timezone label (schedules are evaluated in UTC) |
| `GEOTWIN_PYTHON` | `.venv/bin/python` | Interpreter for pipeline subprocesses |

The daemon loads `.env` from the repo root and sets `PYTHONPATH` to `.:storage`, with the same Docker Compose hostname rewrites as `scripts/sourceme` (`postgres` → `localhost`, etc.).

## Behaviour

- **No burst on start** — jobs are armed at startup; the first run happens at the next cron tick, not immediately.
- **Concurrency** — if a job is still running when its next slot arrives, the new run is skipped (same idea as Kubernetes `concurrencyPolicy: Forbid`).
- **Pipelines** — each run executes `python -m pipelines.run <graph>` in a subprocess; exit codes are logged to `.geotwin/cron.log`.

## Related docs

- Pipeline graphs and env vars: [`storage/pipelines/README.md`](../storage/pipelines/README.md)
- Ingestion architecture: [`docs/ingestion/README.md`](../docs/ingestion/README.md)
- Production CronJobs: [`deploy/README.md`](../deploy/README.md)
