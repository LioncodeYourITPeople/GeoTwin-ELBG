# GeoTwin ingestion scheduler

Local background scheduler for Bonobo ETL pipelines (`storage/pipelines/`). Runs ingestion jobs on cron expressions (UTC).

The daemon lives in [`vendor/cron/`](../vendor/cron/). GeoTwin keeps **schedules** in `cron/schedules.py`, domain job types in `cron/types.py`, argv builders in `cron/commands.py`, and a thin CLI at `python -m cron` (sets `REPO_ROOT` / `.geotwin` state, `CRON_*` env, `storage` on `PYTHONPATH`, then delegates to `vendor.cron`).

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
| `run-now TARGET` | Run one pipeline immediately (`cams`, `cams-weather`, …) |

Makefile aliases: `make cron.start`, `cron.stop`, `cron.status`, `cron.list`, `make cron.run-now JOB=cams`.

## Scheduled jobs

All times are **UTC** (standard 5-field cron syntax).

| Job id | Graph | Schedule | Description |
| --- | --- | --- | --- |
| `cams` | `cams_air_quality` | `0 */6 * * *` | CAMS air-quality forecast |
| `cams-weather` | `cams_weather` | `0 */6 * * *` | CAMS meteorology forecast |
| `eea` | `eea_stations` | `30 2 * * *` | EEA reference air-quality stations |
| `eea-measurements` | `eea_measurements` | `45 2 * * *` | EEA pollutant measurement time series |
| `osm` | `osm_roads` | `0 3 * * 0` | OSM road network summary (Sundays) |
| `eurostat` | `eurostat_context` | `0 4 1 * *` | Eurostat demographic snapshot (1st of month) |
| `sentinel` | `sentinel_catalog` | `15 */12 * * *` | Sentinel STAC catalog metadata |
| `sentinel-indicators` | `sentinel_openeo` | `0 5 * * 1` | openEO NDVI / NO₂ / aerosol / LST composites (Mondays) |
| `dem` | `dem_openeo` | `0 5 1 * *` | Copernicus DEM GLO-30 via openEO (monthly) |
| `reference-geodata` | `reference_geodata` | `0 3 * * 0` | Reference vector layers for GeoServer (OSM, EEA, INSPIRE) |
| `scorpio-sync` | `scorpio_to_postgis` | `30 2 * * *` | Sync Scorpio entity locations to PostGIS for WFS |
| `ml-dataset` | `build-dataset` | `0 6 * * *` | Rebuild unified ML training dataset |
| `ml-train` | `train-rf` | `30 6 * * 1` | Retrain Random Forest risk classifier (Mondays) |
| `ml-forecast` | `run-inference` | `30 6 * * *` | LSTM forecast + RF scoring, publish to Scorpio |
| `ml-score` | `run-inference` | `0 7 * * 1` | RF risk scoring after weekly retrain (Mondays) |
| `municipal-reports` | `generate-all` | `0 8 * * 1` | Weekly municipal analytics CSV reports (Mondays) |
| `gdpr-retention` | — | `0 3 * * 0` | Weekly GDPR retention: purge expired grants, anonymize stale audit PII |

Schedules are defined in `cron/schedules.py`. Jobs with `runner: ml` invoke `python -m ml …`; `runner: report` invokes `python -m reports …`; GDPR jobs run `cron/gdpr_retention.py`; all others use `python -m pipelines.run …`.

## Runtime files

| Path | Purpose |
| --- | --- |
| `.geotwin/cron.pid` | Background process id |
| `.geotwin/cron.log` | Scheduler and pipeline stdout/stderr |
| `.geotwin/backups/` | Local Postgres, Scorpio, and Garage backup archives |
| `.geotwin/data/` | ML datasets and trained model artifacts |

All paths under `.geotwin/` are gitignored. Remove stale pid/log files manually if the daemon exits uncleanly and `stop` reports a stale pid.

## Environment

| Variable | Default | Description |
| --- | --- | --- |
| `GEOTWIN_CRON_POLL_SECONDS` | `30` | How often the daemon checks for due jobs (minimum 5) |
| `GEOTWIN_CRON_TZ` | `UTC` | Documented timezone label (schedules are evaluated in UTC) |
| `GEOTWIN_PYTHON` | `.venv/bin/python` | Interpreter for pipeline subprocesses |
| `GDPR_RETENTION_MONTHS` | `12` | Months before audit PII is pseudonymized by the weekly GDPR job |

The daemon loads `.env` from the repo root and sets `PYTHONPATH` to `.:storage`, with the same Docker Compose hostname rewrites as `scripts/sourceme` (`postgres` → `localhost`, etc.).

## Behaviour

- **No burst on start** — jobs are armed at startup; the first run happens at the next cron tick, not immediately.
- **Concurrency** — if a job is still running when its next slot arrives, the new run is skipped (overlapping runs are not started).
- **Pipelines** — ingestion jobs run `python -m pipelines.run <graph>` in a subprocess.
- **ML jobs** — run `python -m ml <command>` (`build-dataset`, `train-rf`, `run-inference`, …).
- **Reports** — `municipal-reports` runs `python -m reports generate-all` for all pilot municipalities.
- Exit codes are logged to `.geotwin/cron.log`.

## Related docs

- Pipeline graphs and env vars: [`storage/pipelines/README.md`](../storage/pipelines/README.md)
- Ingestion architecture: [`docs/ingestion/README.md`](../docs/ingestion/README.md)
